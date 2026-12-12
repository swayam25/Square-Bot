import datetime
import discord
import logging
import math
import re
import sonolink
from babel.dates import format_timedelta
from collections.abc import Awaitable
from dataclasses import dataclass
from discord import ui
from sonolink.models import Playable, Playlist
from sonolink.models.responses import SearchResult
from square.core import Client
from square.core.context import guild_member
from square.core.view import DesignerView, show_loading
from square.music import artwork, stay
from square.music.core import SquarePlayer, can_play_in, fmt_time, get_player, link_text, session_lock, tag_requester
from square.music.player import discard_stale, schedule_render, stop_player
from square.music.utils import get_source, reply, split_log_text
from square.utils import config
from square.utils.emoji import emoji
from square.utils.helpers import fmt_count, plural

log = logging.getLogger(__name__)

Loaded = Playlist | list[Playable] | Playable

PICKER_LIMIT = 10
PICKER_TIMEOUT = 60.0
PICKER_RESULT_LINGER = 3.0

url_rx = re.compile("https?:\\/\\/(?:www\\.)?.+")
_timestamp_rx = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b|\s*-\s*\d{1,2}:\d{2}(?::\d{2})?\b")


@dataclass(slots=True)
class Enqueued:
    ok: bool
    content: str
    color: int | None = None
    started: bool = False


def clean_query(query: str) -> str:
    return _timestamp_rx.sub("", query.strip("<>"))


def voice_error(member: discord.Member) -> str | None:
    if not member.voice or not member.voice.channel:
        return f"{emoji.error} Join a voice channel first."
    stay_id = stay.channel_id(member.guild.id)
    if stay_id is not None and member.voice.channel.id != stay_id:
        return f"{emoji.error} Join <#{stay_id}> to queue tracks."
    bot_channel = member.guild.me.voice.channel if member.guild.me.voice else None
    if bot_channel is not None and member.voice.channel != bot_channel:
        return f"{emoji.error} You are not in my voice channel."
    if not can_play_in(member.voice.channel):
        return f"{emoji.error} I need the `Connect` and `Speak` permissions."
    return None


async def ensure_connected(client: Client, member: discord.Member) -> tuple[SquarePlayer | None, str | None, bool]:
    """
    The guild's player, connecting to the member's channel if nothing plays yet.

    - Called late, so the bot never idles in a channel while someone picks a song.
    - Returns (player, emoji-prefixed error, whether this call connected) so each caller replies its own way.
    - Leaves the player channel to the caller.
    """
    err = voice_error(member)
    if err:
        return None, err, False
    guild = member.guild
    async with session_lock(guild.id):
        player = get_player(client, guild.id)
        if player is not None and guild.me.voice is not None:
            return player, None, False
        await discard_stale(client, guild)
        channel = member.voice.channel if member.voice else None
        if channel is None:
            return None, f"{emoji.error} Join a voice channel first.", False
        try:
            player = await channel.connect(cls=SquarePlayer)  # type: ignore
        except Exception as exc:
            # A raise here reaches a typed request with no handler, stranding it mid-reaction.
            log.warning("Voice connect failed: %s", exc)
            return None, f"{emoji.error} I couldn't join your voice channel. Try again in a moment.", False
        return player, None, True


def is_link(query: str) -> bool:
    return bool(url_rx.match(query.strip("<>")))


def _search_nodes(client: Client) -> list[sonolink.Node]:
    try:
        best = client.sonolink.get_best_node()
    except RuntimeError:
        return []
    return [best, *(node for node in client.sonolink.nodes if node.is_connected and node is not best)]


async def search_tracks(
    client: Client,
    query: str,
    *,
    source: sonolink.TrackSourceType | str = sonolink.TrackSourceType.YOUTUBE_MUSIC,
    retry: bool = True,
) -> SearchResult | None:
    """
    Searches the nodes best first and returns the first answer, or None.

    - A proxy's bad gateway HTML reaches us as a bare `DecodeError` from sonolink.
    - Autocomplete passes `retry=False` to fit its ~3s deadline.
    """
    nodes = _search_nodes(client)
    for node in nodes if retry else nodes[:1]:
        try:
            result = await node.search_track(query, source=source)
        except Exception as err:
            log.warning("Search failed on node %s: %s", node.id, err)
            continue
        found = result.result
        await artwork.upgrade(found.tracks if isinstance(found, Playlist) else found if isinstance(found, list) else [])
        return result
    return None


async def resolve_query(client: Client, query: str) -> Loaded | str:
    """The search result, or an emoji-prefixed error."""
    result = await search_tracks(client, clean_query(query))
    if result is None or result.is_error():
        return f"{emoji.error} Failed to load the track. Please try again in a moment."
    data = result.result
    if result.is_empty() or data is None or (isinstance(data, (Playlist, list)) and not len(data)):
        return f"{emoji.error} No track found from the given query."
    return data


def _queue_note(player: SquarePlayer) -> str | None:
    queue = player.queue
    if player.shuffled:
        return None
    note = f"Queued at `#{len(queue) + 1}`"
    if player.queue_mode is sonolink.QueueMode.LOOP:
        return note
    current = player.current
    if current is None:
        return note
    if current.is_stream or any(track.is_stream for track in queue):
        return f"{note}, plays after a live stream"
    # `player.remaining` reads 0 while paused, which would make the wait look shorter than it is.
    wait = max(current.length - player.position, 0) + queue.duration_until(len(queue))
    return f"{note}, plays in ~{format_timedelta(datetime.timedelta(milliseconds=wait), locale='en')}"


async def enqueue(
    client: Client, player: SquarePlayer, data: Loaded, requester_id: int, *, now: bool = False
) -> Enqueued:
    if isinstance(data, Playlist):
        queued = [tag_requester(client, track, requester_id) for track in data.tracks]
        src_info = get_source(queued[0].source_name)
        content = (
            f"{src_info['emoji']} Added **{data.name}** with `{fmt_count(len(queued))}` {plural(len(queued), 'track')}."
        )
    else:
        queued = tag_requester(client, data[0] if isinstance(data, list) else data, requester_id)
        src_info = get_source(queued.source_name)
        if queued.is_stream:
            dur = f"{emoji.live} LIVE"
        else:
            dur = format_timedelta(datetime.timedelta(milliseconds=queued.length), locale="en")
        content = f"{src_info['emoji']} Added [**{link_text(queued.title)}** by **{link_text(queued.author)}**]({queued.uri}) [{dur}]."
    async with session_lock(player.guild.id):
        started = not player.current
        if now and not started:
            player.queue.put_at(0, queued)
            await player.skip_to(0)
            content = content.replace(" Added ", " Playing ", 1)
            return Enqueued(True, content, int(src_info["color"]), True)
        note = None if started else _queue_note(player)
        player.queue.put(queued)
        if started:
            await player.play(player.queue.get())
    if note:
        content += f"\n-# {note}"
    return Enqueued(True, content, int(src_info["color"]), started)


async def resolve_and_enqueue(
    client: Client,
    player: SquarePlayer,
    search: Awaitable[Loaded | str],
    requester_id: int,
    *,
    now: bool = False,
) -> Enqueued:
    data = await search
    if isinstance(data, str):
        return Enqueued(False, data, config.color.red)
    return await enqueue(client, player, data, requester_id, now=now)


class TrackPickerView(DesignerView):
    def __init__(self, client: Client, request_msg: discord.Message, tracks: list[Playable]):
        super().__init__(timeout=PICKER_TIMEOUT, disable_on_timeout=False)
        self.client = client
        self.request_msg = request_msg
        self.tracks = tracks[:PICKER_LIMIT]
        self.page = 1
        self.items_per_page = 5
        self.msg: discord.Message | None = None
        self.build()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user is None or interaction.user.id != self.request_msg.author.id:
            await reply(interaction, f"{emoji.error} That isn't your request.", color=config.color.red)
            return False
        return True

    @property
    def pages(self) -> int:
        return max(1, math.ceil(len(self.tracks) / self.items_per_page))

    def build(self) -> None:
        self.clear_items()
        start = (self.page - 1) * self.items_per_page
        container = ui.Container(
            ui.TextDisplay("## Which one?"),
            ui.TextDisplay(
                f"-# {self.request_msg.author.mention} searched for "
                f"`{discord.utils.escape_markdown(self.request_msg.content.strip())[:80]}`"
            ),
        )
        for index, track in enumerate(self.tracks[start : start + self.items_per_page], start=start):
            btn = ui.Button(emoji=emoji.play_white, style=discord.ButtonStyle.grey)
            btn.callback = lambda interaction, track_index=index: self.pick_callback(interaction, track_index)
            container.add_item(
                ui.Section(
                    ui.TextDisplay(
                        f"`{index + 1}.` [**{link_text(track.title)}** by **{link_text(track.author)}**]({track.uri}) "
                        f"[`{fmt_time(track.length)}`]"
                    ),
                    accessory=btn,
                )
            )
        if self.pages > 1:
            container.add_item(ui.Separator())
            container.add_item(ui.TextDisplay(f"-# Viewing Page {self.page}/{self.pages}"))
        self.add_item(container)
        single = self.pages <= 1
        self.add_item(row := ui.ActionRow())
        for btn_emoji, action in (
            (emoji.start_white, "start"),
            (emoji.previous_white, "previous"),
            (emoji.bin_white, "cancel"),
            (emoji.next_white, "next"),
            (emoji.end_white, "end"),
        ):
            btn = ui.Button(
                emoji=btn_emoji,
                style=discord.ButtonStyle.grey,
                disabled=single and action != "cancel",
            )
            btn.callback = (
                self.cancel_callback
                if action == "cancel"
                else lambda interaction, a=action: self.page_callback(interaction, a)
            )
            row.add_item(btn)

    async def page_callback(self, interaction: discord.Interaction, action: str) -> None:
        if action == "start":
            self.page = 1
        elif action == "previous":
            self.page = self.pages if self.page <= 1 else self.page - 1
        elif action == "next":
            self.page = 1 if self.page >= self.pages else self.page + 1
        elif action == "end":
            self.page = self.pages
        self.build()
        await interaction.edit(view=self)

    async def settle(self, content: str, color: int | None) -> None:
        self.stop()
        self.clear_items()
        self.add_item(ui.Container(ui.TextDisplay(content), color=color))
        if self.msg:
            try:
                await self.msg.edit(view=self)
                await self.msg.delete(delay=PICKER_RESULT_LINGER)
            except discord.HTTPException:
                pass
            self.msg = None

    async def pick_callback(self, interaction: discord.Interaction, track_index: int) -> None:
        if not await show_loading(self, interaction):
            return
        guild, member = guild_member(interaction)
        # Resolved now, not when the picker opened: the player may have died while the list sat there.
        player, err, connected_now = await ensure_connected(self.client, member)
        if err or player is None:
            err_emoji, err_text = split_log_text(err or f"{emoji.error} I couldn't join your voice channel.")
            await self.settle(f"{err_emoji} {member.mention} {err_text}".strip(), config.color.red)
            return
        try:
            result = await enqueue(self.client, player, self.tracks[track_index], member.id)
        except Exception:
            if connected_now:
                await stop_player(player, guild)
            self.build()
            await interaction.edit(view=self)
            raise
        await self.settle(result.content.replace("Added", f"{member.mention} added", 1), result.color)
        if result.ok and not result.started:
            schedule_render(self.client, guild.id)

    async def cancel_callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        await self.settle(f"{emoji.error} {self.request_msg.author.mention} cancelled the request.", config.color.red)

    async def on_timeout(self) -> None:
        await self.settle(
            f"{emoji.error} {self.request_msg.author.mention} didn't pick a track in time.", config.color.red
        )
