import asyncio
import collections
import discord
import sonolink
import time
from curl_cffi.requests import AsyncSession
from sonolink.gateway.player.handlers._autoplay import AutoPlayHandler
from sonolink.models import CacheSettings, Filters, HistorySettings, InactivitySettings, Playable
from square.core import Client
from square.music import artwork
from square.utils import config
from square.utils.emoji import Icon, emoji

INACTIVITY_TIMEOUT = 60
# 10 minutes of Lavalink's 5s player updates
PING_SAMPLES = 120
# Lavalink sends no updates while idle, so the deque can hold samples from hours ago
PING_WINDOW_MS = 10 * 60 * 1000
# Each refresh loads up to three YouTube radios, and spamming it could get Lavalink's IP rate limited
PICKS_REFRESH_S = 10
# Must stay under the web's 90s `PLAYLIST` deadline, or the dashboard gives up before the bot can answer
NODE_TIMEOUT = (5, 75)
_MOVE_CLOSE_CODES = (4014, 4022)


async def youtube_twin(node: sonolink.Node, track: Playable) -> str | None:
    """The YouTube Music ID of a track from another service, found by searching its artist and title."""
    try:
        search = await node.search_track(
            f"{track.author} - {track.title}", source=sonolink.TrackSourceType.YOUTUBE_MUSIC
        )
    except Exception:
        return None
    if search.is_error() or search.is_empty() or not isinstance(search.result, list):
        return None
    return search.result[0].identifier


class SquareAutoPlay(AutoPlayHandler):
    """Seeds autoplay from the track's own service. Sonolink builds a YouTube radio from any ID, Spotify ones included."""

    _twin: str | None = None
    _staging = False

    async def stage(self) -> bool:
        """Queues picks without playing one, so the Autoplay list is never empty while autoplay is on. Returns whether it did."""
        queue = self._player.queue
        if self._player.current is None or len(queue) or queue.autoplay_tracks or self._lock.locked():
            return False
        async with self._lock:
            self._staging = True
            try:
                await self._fill_auto_queue()
            finally:
                self._staging = False
        return bool(queue.autoplay_tracks)

    async def auto_play(self) -> Playable | None:
        # Sonolink gives up while the lock is held, which would stop the player if a track ends mid-staging
        if self._staging:
            async with self._lock:
                pass
            if self._player.queue.autoplay_tracks:
                track = self._player.queue.get()
                await self._player.play(track)
                return track
        return await super().auto_play()

    def offered(self, identifier: str) -> bool:
        return identifier in self._seeds

    def replace(self, tracks: list[Playable]) -> None:
        """The old picks stay seeded, so autoplay never offers them again."""
        # NOTE: sonolink has no public call to empty its autoplay lane
        self._player.queue._autoplay_items.clear()
        self._seeds.update(track.identifier for track in tracks)
        self._player.queue.put_autoplay(tracks)

    async def _fill_auto_queue(self) -> Playable | None:
        history = self._player.queue.history
        seed = self._player.current or (history[-1] if history else None)
        source = seed.source_name if seed else None
        self._twin = await youtube_twin(self._player.node, seed) if seed and source == "applemusic" else None
        if source == "spotify":
            self._settings.provider = sonolink.SearchProvider.SPOTIFY
        elif self._twin:
            self._settings.provider = sonolink.SearchProvider.YOUTUBE.format(identifier=self._twin)  # type: ignore
        else:
            self._settings.provider = sonolink.SearchProvider.YOUTUBE
        return await super()._fill_auto_queue()

    async def _apply_discovery(self, tracks: list[Playable]) -> Playable | None:
        tracks = [track for track in tracks if track.identifier != self._twin]
        await artwork.upgrade(tracks)
        if not self._staging:
            return await super()._apply_discovery(tracks)
        self._player.queue.put_autoplay(tracks[: self._settings.discovery_count])
        return None


class SquarePlayer(sonolink.Player):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("history_settings", HistorySettings(enabled=True, max_items=50))
        super().__init__(*args, **kwargs)
        self.autoplay_handler = SquareAutoPlay(self, settings=self._autoplay_handler._settings)
        self._autoplay_handler = self.autoplay_handler
        self.presets: dict[str, Filters] = {}
        self._empty_task: asyncio.Task | None = None
        self.voice_ping: int | None = None
        self.pings: collections.deque[tuple[int, int]] = collections.deque(maxlen=PING_SAMPLES)
        # The server's play counts skip a song repeating back to back, so a looped track counts once
        self.last_counted: str | None = None
        self.leftover: list[Playable] = []  # See `music/leftover.py`
        self.suggesting: tuple[str, asyncio.Task] | None = None
        self.picks_refreshed = float("-inf")  # `time.monotonic()`
        # Teardown flags: a disconnect after `stop_player` must not tear down twice, nor an idle reset run twice
        self.stopped = False
        self.idling = False

    @property
    def connected(self) -> bool:
        return getattr(self, "channel", None) is not None

    async def resume(self) -> None:
        # Sonolink freezes the position on pause but never restarts its clock, so the position would jump by the paused
        # time.
        await super().resume()
        self._last_update = time.monotonic()

    @property
    def shuffled(self) -> bool:
        return self.queue.shuffle_mode is sonolink.ShuffleMode.PERSISTENT

    def toggle_shuffle(self) -> bool:
        self.queue.shuffle_mode = sonolink.ShuffleMode.DEFAULT if self.shuffled else sonolink.ShuffleMode.PERSISTENT
        return self.shuffled

    @property
    def refresh_wait(self) -> float:
        return max(0.0, self.picks_refreshed + PICKS_REFRESH_S - time.monotonic())

    @property
    def autoplay_on(self) -> bool:
        return self.autoplay is sonolink.AutoPlayMode.ENABLED

    async def toggle_autoplay(self) -> bool:
        self.autoplay = sonolink.AutoPlayMode.DISABLED if self.autoplay_on else sonolink.AutoPlayMode.ENABLED
        if self.autoplay_on:
            await self.autoplay_handler.stage()
        else:
            # Sonolink plays staged picks even with autoplay off, with no public call to drop them. Their seeds go too,
            # or re-enabling autoplay finds nothing new.
            dropped = self.queue._autoplay_items
            self.autoplay_handler._seeds.difference_update(track.identifier for track in dropped)
            dropped.clear()
        return self.autoplay_on

    async def settle(self, started: Playable, began: float) -> bool:
        """
        Waits for sonolink to catch up with a just-started track and returns whether it's playing.

        Lavalink can announce it before the play request returns, so `current` and the last position may still be the
        old track's.
        """
        for _ in range(20):
            if self.current is None or self.current.identifier == started.identifier:
                break
            await asyncio.sleep(0.1)
        if self.current is None:
            return False
        self._last_position = started.position
        self._last_update = began
        return True

    async def apply_presets(self) -> None:
        combined = Filters()
        for preset in self.presets.values():
            combined = combined.combine(preset)
        await self.set_filters(combined, seek=True)

    def cleanup(self) -> None:
        self.cancel_empty_timer()
        super().cleanup()

    async def _dispatch_event(self, data: dict) -> None:
        # Sonolink disconnects on these closes, but a bot still in a channel was only moved. A kick has no channel and
        # disconnects.
        if (
            data.get("type") == "WebSocketClosedEvent"
            and data.get("code") in _MOVE_CLOSE_CODES
            and self.guild.me.voice is not None
            and self.guild.me.voice.channel is not None
        ):
            await self._dispatch_voice_update()
            return
        await super()._dispatch_event(data)

    def cancel_empty_timer(self) -> None:
        task = self._empty_task
        self._empty_task = None
        if task and task is not asyncio.current_task():
            task.cancel()

    def _check_inactivity(self) -> None:
        # Sonolink's timer disconnects, so a 24/7 player swaps it for one that only stops playback.
        from square.music import stay

        if not stay.is_stay_channel(self.guild.id, getattr(self.channel, "id", None)):
            super()._check_inactivity()
            return
        self._stop_inactivity_timer()
        voice = self.guild.me.voice
        listening = bool(voice and voice.channel and any(not member.bot for member in voice.channel.members))
        if self.current is None or listening:
            self.cancel_empty_timer()
        elif self._empty_task is None:
            self._empty_task = asyncio.create_task(self._stop_when_empty())

    async def _stop_when_empty(self) -> None:
        from square.music.player import stop_player
        from square.music.utils import music_log

        await asyncio.sleep(INACTIVITY_TIMEOUT)
        # Detached first: the stop ends the track, and the track-end check would cancel this task mid-cleanup.
        self._empty_task = None
        if self.current is None:
            return
        await music_log(
            self.guild.id, f"{emoji.stop_red} Stopped the player since everyone left.", color=config.color.red
        )
        await stop_player(self, self.guild, reason="empty")


_session_locks: dict[int, asyncio.Lock] = {}


def session_lock(guild_id: int) -> asyncio.Lock:
    """
    The guild's playback lock, made on first use.

    Connecting and starting the first track are check-then-act across an await, so two requests at once (common in
    request channels) would connect twice or drop a track.
    """
    return _session_locks.setdefault(guild_id, asyncio.Lock())


def drop_session_lock(guild_id: int) -> None:
    lock = _session_locks.get(guild_id)
    if lock is not None and not lock.locked():
        del _session_locks[guild_id]


def can_play_in(channel: discord.abc.GuildChannel) -> bool:
    permissions = channel.permissions_for(channel.guild.me)
    return permissions.connect and permissions.speak


def get_player(client: Client, guild_id: int) -> SquarePlayer | None:
    guild = client.get_guild(guild_id)
    voice = guild.voice_client if guild else None
    return voice if isinstance(voice, SquarePlayer) else None


def requester_id(player: SquarePlayer, track: Playable) -> int | None:
    rid = getattr(track.extras, "requester", None)
    if rid is None and track.autoplay:
        return player.client.user.id
    return rid


def tag_requester(client: Client, track: Playable, user_id: int) -> Playable:
    fresh = Playable(client=client.sonolink, data=track.data, playlist=track.playlist)
    fresh.extras.requester = user_id
    return fresh


async def fetch_node_info(node: sonolink.Node) -> tuple[sonolink.models.ServerInfo | None, str]:
    start = time.monotonic()
    try:
        info = await node.fetch_info()
    except Exception:
        return None, "N/A"
    return info, f"{round((time.monotonic() - start) * 1000)}ms"


def register_nodes(client: Client) -> None:
    for node in config.lavalink:
        if client.sonolink.get_node(node.host) is not None:
            continue
        client.sonolink.create_node(
            host=node.host,
            port=node.port,
            secure=node.secure,
            password=node.password,
            id=node.host,
            regions=node.regions,
            auto_reconnect=True,
            retries=None,
            session=AsyncSession(timeout=NODE_TIMEOUT),
            inactivity_settings=InactivitySettings(timeout=INACTIVITY_TIMEOUT, mode=sonolink.InactivityMode.ALL_BOTS),
            # Sonolink caches every search forever, failures too, so one hiccup stuck until restart and playlist links
            # went stale.
            cache_settings=CacheSettings(enabled=False),
        )


LOOP_LABELS = {
    sonolink.QueueMode.NORMAL: "Disabled",
    sonolink.QueueMode.LOOP: "Track",
    sonolink.QueueMode.LOOP_ALL: "Queue",
}


def loop_emoji(mode: sonolink.QueueMode) -> Icon:
    if mode is sonolink.QueueMode.LOOP:
        return emoji.loop_one
    return emoji.loop if mode is sonolink.QueueMode.LOOP_ALL else emoji.loop_white


def loop_action(mode: sonolink.QueueMode) -> str:
    if mode is sonolink.QueueMode.NORMAL:
        return "disabled loop"
    return f"enabled {LOOP_LABELS[mode].lower()} loop"


def fmt_time(ms: int | float) -> str:
    total_seconds = ms // 1000
    minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    else:
        return f"{minutes:02d}:{seconds:02d}"


def link_text(text: str) -> str:
    """
    Escapes a title or author for a masked link's text.

    Discord drops the whole link on an unclosed or nested bracket, even an escaped one, so those are closed or dropped.
    """
    chars: list[str] = []
    inside = False
    for char in discord.utils.escape_markdown(text):
        if char == "[":
            if inside:
                continue
            inside = True
        elif char == "]":
            if not inside:
                continue
            inside = False
        chars.append(char)
    if inside:
        chars.append("]")
    return "".join(chars)
