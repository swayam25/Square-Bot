import asyncio
import datetime
import discord
import sonolink
from collections.abc import Awaitable
from discord import ui
from itertools import islice
from pathlib import Path
from sonolink.models import Playable
from square.core import Client
from square.core.context import GuildContext, guild_member
from square.core.view import DesignerView
from square.music import controls, dj, leftover, request, stay, store
from square.music.artwork import cover
from square.music.core import (
    SquarePlayer,
    drop_session_lock,
    fmt_time,
    get_player,
    link_text,
    loop_emoji,
    requester_id,
)
from square.music.errors import MusicError
from square.music.queue import QueueListView
from square.music.utils import delete_quietly, get_source, music_interaction_check, music_log, reply, split_log_text
from square.utils import config
from square.utils.emoji import Icon, emoji
from square.utils.helpers import fmt_count, plural

_render_locks: dict[int, asyncio.Lock] = {}
# Renders asked for mid-flight, and whether any wanted a new message. The in-flight one redraws after, since its state
# may be stale.
_rerender: dict[int, bool] = {}

_BAR_REFRESH_INTERVAL = 10.0
_SEEK_STEP_MS = 10_000
_ENQUEUE_RENDER_DELAY = 1.0
RELOCATE_DELAY = 2.0
DEFAULT_VOLUME = 100
_VOTE_TIMEOUT = 60.0
_VOTE_RESULT_LINGER = 5.0
_UP_NEXT_LIMIT = 4
IDLE_GIF = Path("assets/idle.gif")


def idle_attachment() -> dict:
    if not IDLE_GIF.is_file():
        return {}
    return {"file": discord.File(IDLE_GIF, filename=IDLE_GIF.name)}


def has_idle_gif(message: discord.Message | discord.PartialMessage) -> bool | None:
    attachments = getattr(message, "attachments", None)
    if attachments is None:
        return None
    return any(attachment.filename == IDLE_GIF.name for attachment in attachments)


def idle_edit_attachments(message: discord.Message) -> dict:
    """
    Edit kwargs that add the idle GIF, or nothing when it's there.

    Never removed: Components V2 hides unreferenced attachments, and keeping it saves a ~1MB upload per stop.
    """
    if has_idle_gif(message):
        return {}
    # Passing `attachments=[]` alongside the file replaces the set outright.
    return {"attachments": [], **idle_attachment()}


def _get_render_lock(guild_id: int) -> asyncio.Lock:
    if guild_id not in _render_locks:
        _render_locks[guild_id] = asyncio.Lock()
    return _render_locks[guild_id]


async def render_player(client: Client, guild_id: int, *, force_new: bool = False, wait: bool = False) -> None:
    """
    Renders the single player card.

    - Edits in place while it's the latest message, else reposts at the bottom.
    - A render asked for mid-flight folds into one redraw after it, so the card ends on the latest state. `wait` queues
      as its own render instead.
    - Idle: the resting card in a bound request channel, nothing elsewhere.
    """
    client.dispatch("music_update", guild_id)
    lock = _get_render_lock(guild_id)
    if lock.locked() and not wait:
        _rerender[guild_id] = _rerender.get(guild_id, False) or force_new
        return
    player = get_player(client, guild_id)
    if not (player and player.connected and player.current) and not request.setup_mode(guild_id):
        return
    async with lock:
        while True:
            _rerender.pop(guild_id, None)
            await _render_card(client, guild_id, force_new)
            if guild_id not in _rerender:
                return
            force_new = _rerender[guild_id]


async def _render_card(client: Client, guild_id: int, force_new: bool) -> None:
    # Read after the wait: a `wait=True` caller can hold here while playback stops, and mismatched attachments are a
    # 400, not an absorbed `NotFound`.
    channel = store.play_ch(guild_id)
    if not channel:
        return
    view = MusicView(client, guild_id)
    live = view.live
    bound = request.setup_mode(guild_id)
    if not live and not bound:
        return
    force_new = force_new and not bound
    play_msg, _ = store.play_msg(guild_id)
    # `/set music` mid-session leaves the free-form card in another channel. It can't move, so it's deleted and
    # replaced.
    stale = play_msg is not None and play_msg.channel.id != channel.id
    if play_msg and not force_new and not stale:
        try:
            kwargs: dict = {}
            if not live and not store.card_gif(guild_id):
                if isinstance(play_msg, discord.PartialMessage):
                    play_msg = await channel.fetch_message(play_msg.id)
                kwargs = idle_edit_attachments(play_msg)
            edited = await play_msg.edit(view=view, **kwargs) or play_msg
            store.play_msg(guild_id, edited, view, "set")
            store.card_gif(guild_id, has_idle_gif(edited), "set")
            return
        except discord.NotFound:
            play_msg = None
    coros: list = [channel.send(view=view, **(idle_attachment() if not live else {}))]
    if play_msg:
        coros.append(delete_quietly(play_msg))
    results = await asyncio.gather(*coros, return_exceptions=True)
    new_msg = results[0]
    if isinstance(new_msg, discord.Forbidden):
        store.play_msg(guild_id, mode="clear")
        store.card_gif(guild_id, None, "set")
        return
    if isinstance(new_msg, BaseException):
        return
    store.play_msg(guild_id, new_msg, view, "set")
    store.card_gif(guild_id, has_idle_gif(new_msg), "set")
    store.chat_weight(guild_id, mode="clear")
    if request.setup_mode(guild_id):
        await request.bind_message(guild_id, new_msg.id)


async def stage_autoplay(player: SquarePlayer) -> None:
    if player.autoplay_on and await player.autoplay_handler.stage():
        await render_player(player.client, player.guild.id)


def schedule_render(
    client: Client,
    guild_id: int,
    *,
    delay: float = _ENQUEUE_RENDER_DELAY,
    force_new: bool = False,
) -> None:
    pending = store.render_task(guild_id)
    if pending and not pending.done():
        return

    async def _later() -> None:
        await asyncio.sleep(delay)
        await render_player(client, guild_id, force_new=force_new)

    store.render_task(guild_id, asyncio.create_task(_later()), "set")


async def repaint_deleted_card(client: Client, guild_id: int, deleted_ids: set[int]) -> None:
    """
    Reposts a deleted card the guild still needs.

    - The ticker covers a playing card, not a paused one, a stream or a resting bound card.
    - Waiting on the render lock tells a mod's delete from a relocation's: by then the store holds the new ID.
    """
    play_msg, _ = store.play_msg(guild_id)
    if play_msg is None or play_msg.id not in deleted_ids:
        return
    async with _get_render_lock(guild_id):
        play_msg, _ = store.play_msg(guild_id)
        if play_msg is None or play_msg.id not in deleted_ids:
            return
        store.play_msg(guild_id, mode="clear")
        store.card_gif(guild_id, None, "set")
    await render_player(client, guild_id, wait=True)


def start_progress(client: Client, guild_id: int) -> None:
    task = store.progress_task(guild_id)
    if task:
        task.cancel()
    store.progress_task(guild_id, asyncio.create_task(_progress_loop(client, guild_id)), "set")


async def _progress_loop(client: Client, guild_id: int) -> None:
    player = get_player(client, guild_id)
    if not player or not player.current or player.current.is_stream:
        return
    track = player.current.identifier
    while True:
        await asyncio.sleep(_BAR_REFRESH_INTERVAL)
        current = player.current
        if not player.connected or not current or current.identifier != track:
            return
        if not player.paused:
            await render_player(client, guild_id)


def _cancel_tasks(guild_id: int) -> None:
    vote = store.skip_vote(guild_id)
    if vote:
        vote.stop()
    for task_fn in (store.progress_task, store.render_task):
        task = task_fn(guild_id)
        if task and task is not asyncio.current_task():
            task.cancel()


def cleanup_guild(client: Client, guild_id: int) -> None:
    """
    Releases a guild's in-memory state: locks, tasks and store keys.

    Tasks are cancelled before the flush, and a bound guild's binding is primed back in.
    """
    lock = _render_locks.get(guild_id)
    if lock is not None and not lock.locked():
        del _render_locks[guild_id]
    _rerender.pop(guild_id, None)
    drop_session_lock(guild_id)
    _cancel_tasks(guild_id)
    gif = store.card_gif(guild_id)
    store.flush_store(guild_id)
    if request.prime(client, guild_id):
        store.card_gif(guild_id, gif, "set")
    client.dispatch("music_update", guild_id)


async def clear_player(client: Client, guild_id: int) -> None:
    # Before the flush, which drops the channel and message the repaint needs.
    _cancel_tasks(guild_id)
    if request.setup_mode(guild_id):
        retire = render_player(client, guild_id, wait=True)
    else:
        play_msg, _ = store.play_msg(guild_id)
        retire = delete_quietly(play_msg) if play_msg else asyncio.sleep(0)
    await asyncio.gather(cancel_vote(guild_id), retire)
    cleanup_guild(client, guild_id)


async def set_track_status(player: SquarePlayer) -> None:
    if player.channel is None or player.current is None:
        return
    try:
        await player.channel.set_status(status=f"{emoji.music} Playing **{player.current.title}**")
    except discord.HTTPException:
        pass


async def clear_status(player: SquarePlayer) -> None:
    guild = player.guild
    voice = guild.me.voice
    channel = voice.channel if voice else player.channel
    if channel is None:
        return
    if voice is None and (
        stay.channel_id(guild.id) is not None or not channel.permissions_for(guild.me).manage_channels
    ):
        return
    try:
        await channel.set_status(status=None)
    except discord.HTTPException:
        pass


def stop_verb(guild_id: int) -> str:
    return "stopped" if stay.channel_id(guild_id) is not None else "destroyed"


async def stop_player(
    player: SquarePlayer, guild: discord.Guild, *, force: bool = False, reason: str | None = None
) -> None:
    """
    Clears the VC status, disconnects and deletes the card.

    - Safe to repeat: the disconnect funnels back here and a per-player guard no-ops it.
    - A 24/7 guild stays connected via `idle_player`, unless `force`.
    - `reason` (stopped on its own) keeps the leftover songs. None keeps nothing.
    """
    if player.stopped:
        return
    if reason:
        await leftover.save(player, reason)
    if not force and stay.channel_id(guild.id) is not None and guild.me.voice is not None:
        await idle_player(player, guild)
        return
    player.stopped = True
    await clear_status(player)
    try:
        await player.disconnect(force=True)
    except Exception:
        pass
    await clear_player(player.client, guild.id)


async def idle_player(player: SquarePlayer, guild: discord.Guild) -> None:
    if player.idling:
        return
    player.idling = True
    try:
        player.cancel_empty_timer()
        player.autoplay = sonolink.AutoPlayMode.DISABLED
        player.autoplay_handler._seeds.clear()
        player.queue.shuffle_mode = sonolink.ShuffleMode.DEFAULT
        had_filters = bool(player.presets)
        player.presets.clear()
        try:
            if had_filters:
                await player.apply_presets()  # Before the stop: it seeks, which needs a track.
            await player.stop(clear_queue=True, clear_history=True)
            if player.paused:
                await player.resume()
            if player.volume != DEFAULT_VOLUME:
                await player.set_volume(DEFAULT_VOLUME)
        except Exception:
            pass
        await asyncio.gather(clear_status(player), clear_player(player.client, guild.id))
    finally:
        player.idling = False


async def discard_stale(client: Client, guild: discord.Guild) -> None:
    """
    Drops a voice client that outlived its connection, e.g.

    after a kick. Flagged stopped first, or its disconnect would run `stop_player` and tear down whatever connected
    since.
    """
    stale = guild.voice_client
    if stale is None:
        return
    if isinstance(stale, SquarePlayer):
        stale.stopped = True
        await clear_status(stale)
    try:
        await stale.disconnect(force=True)
    except Exception:
        pass
    await clear_player(client, guild.id)


async def release_guild(client: Client, guild_id: int) -> None:
    """
    Ends a guild's session after its request channel is gone.

    Stops playback instead of guessing a new card channel. Callers unbind first.
    """
    player = get_player(client, guild_id)
    guild = client.get_guild(guild_id)
    if player and guild:
        await stop_player(player, guild)
    else:
        cleanup_guild(client, guild_id)


async def skip_or_stop(player: SquarePlayer, guild: discord.Guild) -> None:
    # Sonolink's skip replays a looping track, so the loop is lifted for the skip and then holds the next track.
    looping = player.queue_mode is sonolink.QueueMode.LOOP
    if looping:
        player.queue_mode = sonolink.QueueMode.NORMAL
    try:
        await player.skip()
    except sonolink.QueueEmpty, sonolink.AutoPlaySeedMissing:
        await stop_player(player, guild)
    finally:
        if looping:
            player.queue_mode = sonolink.QueueMode.LOOP


async def cancel_vote(guild_id: int) -> None:
    vote = store.skip_vote(guild_id)
    if not vote:
        return
    vote.stop()
    store.skip_vote(guild_id, mode="clear")
    await vote.discard()


async def slash_log(
    ctx: GuildContext,
    content: str,
    *,
    color: int | None = None,
    render: bool = True,
) -> None:
    log_emoji, text = split_log_text(content)
    log = music_log(ctx.guild.id, f"{log_emoji} {ctx.author.mention} {text}".strip(), color=color)
    await asyncio.gather(
        reply(ctx, content, color=color), log, *([render_player(ctx.bot, ctx.guild.id)] if render else [])
    )


class MusicContainer(ui.Container):
    def __init__(self, player: SquarePlayer, track: Playable):
        super().__init__()
        rid = requester_id(player, track)
        info = (
            f"{emoji.user} **Requested By**: {f'<@{rid}>' if rid else 'Unknown'}\n"
            f"{emoji.mic} **Artist**: {get_source(track.source_name)['emoji']} {track.author}"
        )
        texts: list[ui.ViewItem] = [
            ui.TextDisplay(f"## [{link_text(track.title)}]({track.uri})"),
            ui.TextDisplay(info),
        ]
        artwork = cover(track)
        self.items = [ui.Section(*texts, accessory=ui.Thumbnail(url=artwork))] if artwork else texts
        self.items.append(ui.TextDisplay(self.progress_bar(player, track)))

    @staticmethod
    def progress_bar(player: SquarePlayer, track: Playable, bar_length: int = 10) -> str:
        length = track.length
        last = bar_length - 1
        head = last if track.is_stream else round(last * min(player.position / length, 1)) if length else 0
        if head == 0:
            bar = f"{emoji.bar_head_start}{str(emoji.bar_rest) * (last - 1)}{emoji.bar_end}"
        elif head == last:
            bar = f"{emoji.bar_start}{str(emoji.bar_played) * (last - 1)}{emoji.bar_head_end}"
        else:
            bar = (
                f"{emoji.bar_start}{str(emoji.bar_played) * (head - 1)}{emoji.bar_head}"
                f"{str(emoji.bar_rest) * (last - 1 - head)}{emoji.bar_end}"
            )
        if track.is_stream:
            return f"{emoji.live} **LIVE** {bar}"
        return f"`{fmt_time(player.position)}` {bar} `{fmt_time(length)}`"


class UpNextContainer(ui.Container):
    def __init__(self, player: SquarePlayer, view: MusicView):
        super().__init__()
        # Indexed, not `queue.tracks`, which copies the whole queue on every paint.
        queue = player.queue
        total = len(queue)
        self.add_item(ui.TextDisplay(f"### {emoji.skip} Up Next"))
        if total:
            for index in range(min(total, _UP_NEXT_LIMIT)):
                track = queue[index]
                btn = ui.Button(
                    emoji=emoji.play_white,
                    style=discord.ButtonStyle.grey,
                    custom_id=f"up_next_play_{index}",
                )
                btn.callback = lambda interaction, ident=track.identifier: view.play_now_callback(interaction, ident)
                self.add_item(
                    ui.Section(
                        ui.TextDisplay(
                            f"`{index + 1}.` [**{link_text(track.title)}** by **{link_text(track.author)}**]({track.uri}) "
                            f"[`{fmt_time(track.length)}`]"
                        ),
                        accessory=btn,
                    )
                )
            # duration_until ignores loop mode, unlike total_duration, which reports inf while looping.
            runtime = fmt_time(queue.duration_until(total))
            remaining = total - _UP_NEXT_LIMIT
            self.add_item(
                ui.TextDisplay(f"-# {f'+{fmt_count(remaining)} more • ' if remaining > 0 else ''}`{runtime}` total")
            )
        elif player.autoplay_on and (picks := queue.autoplay_tracks):
            self.add_item(
                ui.TextDisplay(
                    "\n".join(
                        f"`{index + 1}.` [**{link_text(track.title)}** by **{link_text(track.author)}**]({track.uri}) "
                        f"[`{fmt_time(track.length)}`]"
                        for index, track in enumerate(islice(picks, _UP_NEXT_LIMIT))
                    )
                )
            )
            remaining = len(picks) - _UP_NEXT_LIMIT
            footer = (
                f"{fmt_count(remaining)} more {plural(remaining, 'autoplay pick')}"
                if remaining > 0
                else "Autoplay picks"
            )
            self.add_item(ui.TextDisplay(f"-# {emoji.autoplay} {footer}"))
        elif player.autoplay_on:
            self.add_item(ui.TextDisplay(f"-# {emoji.autoplay} Nothing queued. Autoplay takes over when this ends."))
        else:
            self.add_item(ui.TextDisplay("-# Nothing up next. Queue something to keep the music going."))
        self.add_item(
            ui.TextDisplay(
                f"-# Drag to reorder and follow live lyrics in the {emoji.music} [web player]({config.dashboard_url}/guild/{player.guild.id}/player)."
            )
        )


class IdleContainer(ui.Container):
    def __init__(self, guild_id: int):
        super().__init__()
        self.add_item(ui.TextDisplay("## Nothing is being played"))
        if IDLE_GIF.is_file():
            self.add_item(ui.MediaGallery(discord.MediaGalleryItem(url=f"attachment://{IDLE_GIF.name}")))
        if request.setup_mode(guild_id):
            hint = "Send a track name or a link in this channel to queue it."
        else:
            hint = "Run `/play` to queue a track."
        self.add_item(
            ui.Section(
                ui.TextDisplay(hint),
                accessory=ui.Button(
                    label="Open player",
                    emoji=emoji.music_white,
                    style=discord.ButtonStyle.link,
                    url=f"{config.dashboard_url}/guild/{guild_id}/player",
                ),
            )
        )


class MusicView(DesignerView):
    def __init__(self, client: Client, guild_id: int):
        super().__init__(timeout=None)
        self.client = client
        self.guild_id = guild_id
        self.player = get_player(client, guild_id)
        self.interaction_check = lambda interaction: music_interaction_check(
            player=self.player, interaction=interaction, view=self
        )
        self.build()

    @property
    def track(self) -> Playable | None:
        return self.player.current if self.player and self.player.connected else None

    @property
    def live(self) -> bool:
        return self.track is not None

    def build(self):
        self.clear_items()
        if self.player and (track := self.track):
            self.add_item(MusicContainer(self.player, track))
            if request.setup_mode(self.guild_id):
                self.add_item(UpNextContainer(self.player, self))
        else:
            self.add_item(IdleContainer(self.guild_id))
        for buttons in self._rows():
            self.add_item(row := ui.ActionRow())
            for btn_emoji, action, disabled in buttons:
                btn = ui.Button(
                    emoji=btn_emoji,
                    custom_id=action,
                    style=discord.ButtonStyle.grey,
                    disabled=disabled or not self.live,
                )
                btn.callback = getattr(self, f"{action}_callback")
                row.add_item(btn)

    def _rows(self) -> list[list[tuple[Icon, str, bool]]]:
        track = self.track
        player = self.player if track else None
        is_stream = bool(track and track.is_stream)
        queue_mode = player.queue_mode if player else sonolink.QueueMode.NORMAL
        shuffled = bool(player and player.shuffled)
        autoplay_on = bool(player and player.autoplay_on)
        return [
            [
                (emoji.back_white, "previous", not (player and player.history)),
                (emoji.rewind10s_white, "rewind", is_stream),
                (emoji.play_white if player and player.paused else emoji.pause_white, "pause", False),
                (emoji.forward10s_white, "forward", is_stream),
                (emoji.skip_white, "skip", False),
            ],
            [
                (loop_emoji(queue_mode), "loop", False),
                (emoji.shuffle if shuffled else emoji.shuffle_white, "shuffle", False),
                (emoji.stop_white, "stop", False),
                (emoji.autoplay if autoplay_on else emoji.autoplay_white, "autoplay", False),
                (emoji.queue_white, "queue", False),
            ],
        ]

    async def _control(self, interaction: discord.Interaction, action: Awaitable[str], *, confirm: bool = False):
        try:
            confirmation = await action
        except MusicError as exc:
            await reply(interaction, f"{emoji.error} {exc}", color=config.color.red)
            return
        if confirm:
            await reply(interaction, confirmation)

    async def pause_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._control(interaction, controls.set_paused(*guild_member(interaction)))

    async def stop_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._control(interaction, controls.stop(*guild_member(interaction)))

    async def skip_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        channel = interaction.channel if isinstance(interaction.channel, discord.abc.Messageable) else None
        await self._control(interaction, controls.skip(*guild_member(interaction), channel=channel), confirm=True)

    async def previous_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._control(interaction, controls.previous(*guild_member(interaction)))

    async def rewind_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._control(interaction, controls.seek_by(*guild_member(interaction), -_SEEK_STEP_MS))

    async def forward_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._control(interaction, controls.seek_by(*guild_member(interaction), _SEEK_STEP_MS))

    async def queue_callback(self, interaction: discord.Interaction):
        guild, member = guild_member(interaction)
        try:
            player = controls.require_player(guild, member, need_track=False)
        except MusicError as exc:
            await reply(interaction, f"{emoji.error} {exc}", color=config.color.red)
            return
        await interaction.response.send_message(view=QueueListView(self.client, guild, player), ephemeral=True)

    async def play_now_callback(self, interaction: discord.Interaction, identifier: str) -> None:
        await interaction.response.defer()
        guild, member = guild_member(interaction)
        queue = self.player.queue if self.player else []
        # By identifier: `/queue` can reorder without repainting, so a stale index would skip the wrong track.
        index = next((i for i in range(len(queue)) if queue[i].identifier == identifier), None)
        if index is None:
            await render_player(self.client, guild.id)
            return
        await self._control(interaction, controls.jump(guild, member, index, identifier))

    async def loop_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        mode = controls.next_loop(self.player) if self.player else sonolink.QueueMode.NORMAL
        await self._control(interaction, controls.set_loop(*guild_member(interaction), mode))

    async def shuffle_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._control(interaction, controls.set_shuffle(*guild_member(interaction)))

    async def autoplay_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        await self._control(interaction, controls.set_autoplay(*guild_member(interaction)))


class VoteSkipView(DesignerView):
    def __init__(self, client: Client, player: SquarePlayer, starter: discord.Member, track: Playable):
        # Our own deadline: pycord refreshes the view timeout on every press, even rejected ones, so mashing would
        # extend it.
        super().__init__(timeout=None)
        self.client = client
        self.player = player
        self.guild_id = player.guild.id
        self.track = track
        self.starter = starter
        self.voters: set[int] = {starter.id}
        self.msg: discord.Message | None = None
        self.expires_at = discord.utils.utcnow() + datetime.timedelta(seconds=_VOTE_TIMEOUT)
        self.rendered: tuple[int, int] = (len(self.voters), dj.votes_needed(len(dj.listeners(player))))
        self.deadline = asyncio.create_task(self._expire())
        self.interaction_check = lambda interaction: music_interaction_check(
            player=self.player, interaction=interaction, view=self
        )
        self.build()

    async def _expire(self) -> None:
        await discord.utils.sleep_until(self.expires_at)
        await self.on_timeout()

    def stop(self) -> None:
        super().stop()
        # Never cancel from inside the deadline itself, so an expiring vote can finish tidying up.
        if self.deadline is not asyncio.current_task():
            self.deadline.cancel()

    @property
    def needed(self) -> int:
        return dj.votes_needed(len(dj.listeners(self.player)))

    def build(self):
        self.clear_items()
        btn = ui.Button(
            label=f"{len(self.voters)}/{self.needed}",
            emoji=emoji.skip_white,
            style=discord.ButtonStyle.grey,
        )
        btn.callback = self.vote_callback
        self.add_item(
            ui.Container(
                ui.Section(
                    ui.TextDisplay("## Vote Skip"),
                    ui.TextDisplay(
                        f"[**{link_text(self.track.title)}**]({self.track.uri})\n"
                        f"-# Skip requested by {self.starter.mention} [ends {discord.utils.format_dt(self.expires_at, 'R')}]"
                    ),
                    accessory=btn,
                ),
            )
        )

    async def add_vote(self, member: discord.Member) -> str:
        if member.id in self.voters:
            raise MusicError("You already voted to skip.")
        self.voters.add(member.id)
        if len(self.voters) >= self.needed:
            await self.resolve()
            return f"{emoji.skip} Vote passed."
        self.client.dispatch("music_update", self.guild_id)
        await self.render()
        return f"{emoji.success} Vote counted `{len(self.voters)}/{self.needed}`."

    async def render(self) -> None:
        state = (len(self.voters), self.needed)
        if state == self.rendered or not self.msg:
            return
        self.rendered = state
        self.build()
        try:
            await self.msg.edit(view=self)
        except discord.HTTPException:
            pass

    async def refresh(self) -> None:
        if self.is_finished():
            return
        listening = dj.listeners(self.player)
        if not listening:
            self.stop()
            self.release()
            await self.discard()
            return
        self.voters &= {member.id for member in listening}
        if self.voters and len(self.voters) >= self.needed:
            await self.resolve()
            return
        self.client.dispatch("music_update", self.guild_id)
        await self.render()

    async def vote_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        _, member = guild_member(interaction)
        if dj.is_dj(member, self.player):
            await self.resolve()
            return
        if member not in dj.listeners(self.player):
            await reply(interaction, f"{emoji.error} Undeafen to vote on a skip.", color=config.color.red)
            return
        try:
            await reply(interaction, await self.add_vote(member), color=config.color.green)
        except MusicError as exc:
            await reply(interaction, f"{emoji.error} {exc}", color=config.color.red)

    async def resolve(self) -> None:
        if self.is_finished():
            # Two presses can land either side of the DJ lookup; only the first gets to advance the queue.
            return
        self.stop()
        self.release()
        await self.settle(f"{emoji.skip} {self.starter.mention} vote skipped **{self.track.title}**.")
        guild = self.client.get_guild(self.guild_id)
        if guild:
            await skip_or_stop(self.player, guild)

    async def settle(self, outcome: str, *, color: int | None = None) -> None:
        if not self.msg:
            return
        self.clear_items()
        self.add_item(ui.Container(ui.TextDisplay(outcome), color=color))
        try:
            await self.msg.edit(view=self)
            await self.msg.delete(delay=_VOTE_RESULT_LINGER)
        except discord.HTTPException:
            pass
        self.msg = None

    def release(self) -> None:
        if store.skip_vote(self.guild_id) is self:
            store.skip_vote(self.guild_id, mode="clear")
            self.client.dispatch("music_update", self.guild_id)

    async def discard(self) -> None:
        if self.msg:
            await delete_quietly(self.msg)
            self.msg = None

    async def on_timeout(self) -> None:
        self.stop()
        self.release()
        await self.settle(f"{emoji.error} {self.starter.mention}'s skip vote expired.", color=config.color.red)
