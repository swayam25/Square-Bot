import asyncio
import discord
import msgspec
import sonolink
from collections.abc import Awaitable
from litestar import Request, Response, Router, delete, get, post
from litestar.di import Provide
from litestar.exceptions import ServiceUnavailableException
from litestar.openapi import ResponseSpec
from litestar.params import Parameter
from square.api import resolve
from square.api.auth import provide_member, provide_member_guild
from square.api.schemas import (
    LISTENER_LIMIT,
    QUEUE_LIMIT,
    CatalogAlbumPage,
    CatalogArtistPage,
    CatalogCharts,
    CatalogExplore,
    CatalogPlaylist,
    CatalogPlaylistPage,
    CatalogSearch,
    Loop,
    PlayerState,
    Problem,
    QueuePage,
    QueueRequesters,
    QueueState,
    SavedQueue,
    SavedTracks,
    Schema,
    SearchResults,
    SearchSource,
    ServerSongs,
    Snowflake,
    SuggestedTracks,
    Track,
    VoiceStats,
    catalog_album_out,
    catalog_artist_out,
    catalog_charts_out,
    catalog_explore_out,
    catalog_playlist_out,
    catalog_playlists_out,
    catalog_search_out,
    history_out,
    live_player,
    player_out,
    queue_out,
    queue_page_out,
    queue_requesters_out,
    saved_queue_out,
    saved_tracks_out,
    search_out,
    server_song_out,
    suggestions_out,
    voice_out,
)
from square.core import Client
from square.db.funcs.plays import drop_saved_queue, fetch_plays, fetch_saved_queue, save_queue
from square.music import catalog, controls, dj, leftover
from square.music.catalog import CatalogError, SearchKind
from square.music.controls import VOLUME_RANGE
from square.music.errors import MusicError, QueueChanged
from square.music.filters import EQ_PRESETS
from square.music.leftover import SAVED_LIMIT
from square.music.play import clean_query, is_link, search_tracks
from square.music.suggest import suggestions
from square.music.utils import music_log, split_log_text
from typing import Annotated, get_args

REFUSED = {
    409: ResponseSpec(
        data_container=Problem, description="The queue changed since it was read", generate_examples=False
    ),
    422: ResponseSpec(data_container=Problem, description="The bot refused the control", generate_examples=False),
}
_LOOP: dict[Loop, sonolink.QueueMode] = {
    "off": sonolink.QueueMode.NORMAL,
    "track": sonolink.QueueMode.LOOP,
    "queue": sonolink.QueueMode.LOOP_ALL,
}

Index = Annotated[int, msgspec.Meta(ge=0)]
SEARCH_LIMIT = 10
SEARCH_SOURCES: dict[str, sonolink.TrackSourceType | str] = {
    "youtube_music": sonolink.TrackSourceType.YOUTUBE_MUSIC,
    "youtube": sonolink.TrackSourceType.YOUTUBE,
    "spotify": sonolink.TrackSourceType.SPOTIFY,
    "apple_music": "amsearch",  # Served by the node's LavaSrc plugin, which sonolink has no enum member for
}
if set(SEARCH_SOURCES) != set(get_args(SearchSource)):
    raise RuntimeError("SEARCH_SOURCES must map exactly the SearchSource values")


class Done(Schema):
    message: str
    note: str | None = None


class EqPreset(Schema):
    name: str
    label: str
    description: str
    slot: str


class Paused(Schema):
    paused: bool


class Seek(Schema):
    position_ms: Annotated[int, msgspec.Meta(ge=0)]


class Volume(Schema):
    volume: Annotated[int, msgspec.Meta(ge=VOLUME_RANGE[0], le=VOLUME_RANGE[1])]


class LoopMode(Schema):
    mode: Loop


class Toggle(Schema):
    enabled: bool


class EqToggle(Schema):
    preset: str
    enabled: bool


class QueuedTrack(Schema):
    """A queued track, by its position and the identifier the dashboard saw there, so a stale view can't hit another."""

    index: Index
    identifier: str


class Replay(QueuedTrack):
    now: Annotated[bool, msgspec.Meta(description="Play it right away instead of queueing it")] = False


class QueueMove(QueuedTrack):
    to: Index


class PlayQuery(Schema):
    query: Annotated[str, msgspec.Meta(min_length=1, max_length=500)]
    now: Annotated[bool, msgspec.Meta(description="Play it right away instead of queueing it")] = False


class Requester(Schema):
    user_id: Snowflake


def _reply(guild: discord.Guild, content: str) -> Done:
    message, note = resolve.split(guild, content)
    return Done(message=message, note=note)


async def _done(guild: discord.Guild, action: Awaitable[str]) -> Done:
    return _reply(guild, await action)


@get("/player", summary="What's playing right now. `/live` pushes the same shape as it changes")
async def music_player(client: Client, guild: discord.Guild, member: discord.Member) -> PlayerState:
    return player_out(client, guild, member)


@get("/queue", summary="The upcoming tracks. `/live` pushes the same shape as it changes")
async def music_queue(client: Client, guild: discord.Guild) -> QueueState:
    return queue_out(client, guild)


@get("/queue/page", summary="A slice of the upcoming tracks, searched or narrowed to one member if asked")
async def music_queue_page(
    client: Client,
    guild: discord.Guild,
    offset: Annotated[int, Parameter(ge=0, le=100_000_000, description="How many matching tracks to skip")] = 0,
    limit: Annotated[int, Parameter(ge=1, le=QUEUE_LIMIT)] = QUEUE_LIMIT,
    q: Annotated[
        str | None, Parameter(min_length=1, max_length=200, description="Matches the title, artist or who added it")
    ] = None,
    requester: Annotated[
        str | None, Parameter(pattern=r"^\d{17,20}$", description="Only tracks this member added")
    ] = None,
) -> QueuePage:
    return queue_page_out(client, guild, offset, limit, q, int(requester) if requester else None)


@get("/queue/requesters", summary="Members with tracks in the queue, most tracks first")
async def music_queue_requesters(
    client: Client,
    guild: discord.Guild,
    q: Annotated[str | None, Parameter(min_length=1, max_length=100, description="Matches their name")] = None,
    limit: Annotated[int, Parameter(ge=1, le=LISTENER_LIMIT)] = 20,
) -> QueueRequesters:
    return queue_requesters_out(client, guild, q, limit)


@get("/history", summary="Tracks played this session, newest first")
async def music_history(client: Client, guild: discord.Guild) -> list[Track]:
    return history_out(live_player(client, guild.id))


@get("/search", summary="Search for tracks, or see what a link points to")
async def search_music(
    client: Client,
    guild: discord.Guild,  # Asked for so membership is checked
    q: Annotated[str, Parameter(min_length=1, max_length=500, description="A track name, or a track or playlist link")],
    source: Annotated[SearchSource, Parameter(description="Where to search. Links ignore it")] = "youtube_music",
) -> SearchResults:
    link = is_link(q)
    result = await search_tracks(client, clean_query(q) if link else q, source=SEARCH_SOURCES[source], retry=False)
    if result is None or result.is_error():
        raise ServiceUnavailableException("Search isn't available right now")
    if result.is_empty() or result.result is None:
        return SearchResults(playlist=None, tracks=[])
    return search_out(result.result, 1 if link else SEARCH_LIMIT)


@get(
    "/suggestions",
    summary="Songs and artists like the one playing from YouTube Music, leaving out what's queued, picked or played",
)
async def music_suggestions(client: Client, guild: discord.Guild) -> SuggestedTracks:
    player = live_player(client, guild.id)
    return suggestions_out(await _catalog(suggestions(player)) if player else None)


CatalogId = Annotated[str, Parameter(pattern=r"^[\w-]{8,64}$", description="A YouTube Music ID")]


async def _catalog[T](fetch: Awaitable[T]) -> T:
    try:
        return await fetch
    except CatalogError:
        raise ServiceUnavailableException("The music catalog didn't answer. Try again in a moment.") from None


@get("/catalog/search", summary="Search YouTube Music for songs, videos, albums, artists or playlists")
async def catalog_search(
    guild: discord.Guild,  # Asked for so membership is checked
    q: Annotated[str, Parameter(min_length=1, max_length=200, description="What to look for")],
    kind: Annotated[
        SearchKind, Parameter(query="type", description="One kind of result, or `all` for the best of each")
    ] = "all",
) -> CatalogSearch:
    return catalog_search_out(await _catalog(catalog.search(q, kind)))


@get("/catalog/artists/{artist_id:str}", summary="An artist's page on YouTube Music")
async def catalog_artist(guild: discord.Guild, artist_id: CatalogId) -> CatalogArtistPage:
    return catalog_artist_out(await _catalog(catalog.artist(artist_id)))


@get("/catalog/albums/{album_id:str}", summary="An album and its tracks on YouTube Music")
async def catalog_album(guild: discord.Guild, album_id: CatalogId) -> CatalogAlbumPage:
    return catalog_album_out(await _catalog(catalog.album(album_id)))


@get("/catalog/playlists/{playlist_id:str}", summary="A playlist and its first 100 tracks on YouTube Music")
async def catalog_playlist(guild: discord.Guild, playlist_id: CatalogId) -> CatalogPlaylistPage:
    return catalog_playlist_out(await _catalog(catalog.playlist(playlist_id)))


@get("/catalog/explore", summary="New releases, trending songs and the moods and genres on YouTube Music")
async def catalog_explore(guild: discord.Guild) -> CatalogExplore:
    return catalog_explore_out(await _catalog(catalog.explore()))


@get("/catalog/charts", summary="YouTube Music's charts for a country, or the whole world")
async def catalog_charts(
    guild: discord.Guild,
    region: Annotated[
        str, Parameter(pattern=r"^[A-Z]{2}$", description="A country code from `regions`, or ZZ for the whole world")
    ] = catalog.GLOBAL,
) -> CatalogCharts:
    return catalog_charts_out(await _catalog(catalog.charts(region)))


@get("/catalog/featured", summary="YouTube Music's own playlists for a mood or genre")
async def catalog_featured(
    guild: discord.Guild,
    mood: Annotated[str, Parameter(min_length=1, max_length=100, description="A mood or genre from explore")],
) -> list[CatalogPlaylist]:
    return catalog_playlists_out(await _catalog(catalog.featured(mood)))


SERVER_SONGS = 20
SAVED_PREVIEW = 4
SAVED_PAGE = 50


@get("/saved-queue", summary="The songs left when the player last stopped on its own, kept for a week")
async def saved_queue(guild: discord.Guild) -> SavedQueue | None:
    saved = await fetch_saved_queue(guild.id)
    return saved_queue_out(saved, SAVED_PREVIEW) if saved else None


@get("/saved-queue/tracks", summary="A slice of the saved songs, in the order they were queued")
async def saved_queue_tracks(
    guild: discord.Guild,
    offset: Annotated[int, Parameter(ge=0, le=SAVED_LIMIT, description="How many songs to skip")] = 0,
    limit: Annotated[int, Parameter(ge=1, le=SAVED_PAGE)] = SAVED_PAGE,
) -> SavedTracks | None:
    saved = await fetch_saved_queue(guild.id)
    return saved_tracks_out(saved, offset, limit) if saved else None


@post("/saved-queue/resume", summary="Queue the saved songs again", status_code=200, responses=REFUSED)
async def resume_saved_queue(client: Client, guild: discord.Guild, member: discord.Member) -> Done:
    saved = await fetch_saved_queue(guild.id)
    # Taken before queueing, so two members resuming at once can't queue it twice
    if saved is None or not await drop_saved_queue(guild.id):
        raise MusicError("Those songs were already resumed or cleared.")
    try:
        result = await controls.play(
            client, guild, member, "", channel=None, loaded=leftover.as_playlist(client, saved)
        )
    except Exception:
        await save_queue(guild.id, saved.tracks, saved.reason)
        raise
    icon, text = split_log_text(result.content)
    await music_log(guild.id, f"{icon} {member.mention} {text}".strip(), color=result.color)
    return _reply(guild, result.content)


@delete("/saved-queue", summary="Throw the saved songs away", status_code=200, responses=REFUSED)
async def clear_saved_queue(client: Client, guild: discord.Guild, member: discord.Member) -> Done:
    if not dj.is_dj(member, live_player(client, guild.id)):
        raise MusicError("Only a DJ can do that.")
    if not await drop_saved_queue(guild.id):
        raise MusicError("Those songs were already resumed or cleared.")
    return Done(message="Cleared the saved songs.", note=None)


@get("/server-songs", summary="What this server played last and plays most, kept across restarts")
async def server_songs(guild: discord.Guild) -> ServerSongs:
    recent, popular = await asyncio.gather(
        fetch_plays(guild.id, "recent", SERVER_SONGS), fetch_plays(guild.id, "popular", SERVER_SONGS)
    )
    return ServerSongs(
        recent=[server_song_out(row) for row in recent], popular=[server_song_out(row) for row in popular]
    )


@get("/voice", summary="Voice connection stats: ping history, the channel's bitrate and region, and the Lavalink node")
async def voice_stats(client: Client, guild: discord.Guild) -> VoiceStats:
    return await voice_out(live_player(client, guild.id))


@post(
    "/play",
    summary="Search for a query and queue it, or play it now, joining the member's voice channel",
    status_code=200,
    responses=REFUSED,
)
async def play_query(client: Client, guild: discord.Guild, member: discord.Member, data: PlayQuery) -> Done:
    result = await controls.play(client, guild, member, data.query, channel=None, now=data.now)
    icon, text = split_log_text(result.content)
    await music_log(guild.id, f"{icon} {member.mention} {text}".strip(), color=result.color)
    return _reply(guild, result.content)


@post("/history/replay", summary="Queue a played track again, or play it now", status_code=200, responses=REFUSED)
async def replay_track(guild: discord.Guild, member: discord.Member, data: Replay) -> Done:
    return await _done(guild, controls.replay(guild, member, data.index, data.identifier, now=data.now))


@get("/eq-presets", summary="The equalizer presets, in the order the dashboard should list them")
async def eq_presets(guild: discord.Guild) -> list[EqPreset]:  # Asked for so membership is checked
    return [
        EqPreset(name=name, label=preset.label, description=preset.description, slot=preset.slot)
        for name, preset in EQ_PRESETS.items()
    ]


@post("/pause", summary="Pause or resume", status_code=200, responses=REFUSED)
async def pause_player(guild: discord.Guild, member: discord.Member, data: Paused) -> Done:
    return await _done(guild, controls.set_paused(guild, member, data.paused))


@post("/stop", summary="Stop the player", status_code=200, responses=REFUSED)
async def stop_player(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.stop(guild, member))


@post("/skip", summary="Skip, or vote to skip for members who aren't DJs", status_code=200, responses=REFUSED)
async def skip_track(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.skip(guild, member))


@post("/previous", summary="Go back to the last track", status_code=200, responses=REFUSED)
async def previous_track(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.previous(guild, member))


@post("/seek", summary="Jump to a position in the track", status_code=200, responses=REFUSED)
async def seek_track(guild: discord.Guild, member: discord.Member, data: Seek) -> Done:
    return await _done(guild, controls.seek(guild, member, data.position_ms))


@post("/volume", summary="Set the volume", status_code=200, responses=REFUSED)
async def set_volume(guild: discord.Guild, member: discord.Member, data: Volume) -> Done:
    return await _done(guild, controls.set_volume(guild, member, data.volume))


@post("/loop", summary="Loop nothing, the track or the queue", status_code=200, responses=REFUSED)
async def set_loop(guild: discord.Guild, member: discord.Member, data: LoopMode) -> Done:
    return await _done(guild, controls.set_loop(guild, member, _LOOP[data.mode]))


@post("/shuffle", summary="Turn shuffle on or off", status_code=200, responses=REFUSED)
async def set_shuffle(guild: discord.Guild, member: discord.Member, data: Toggle) -> Done:
    return await _done(guild, controls.set_shuffle(guild, member, data.enabled))


@post("/autoplay", summary="Turn autoplay on or off", status_code=200, responses=REFUSED)
async def set_autoplay(guild: discord.Guild, member: discord.Member, data: Toggle) -> Done:
    return await _done(guild, controls.set_autoplay(guild, member, data.enabled))


@post("/eq", summary="Turn an equalizer preset on or off", status_code=200, responses=REFUSED)
async def set_eq(guild: discord.Guild, member: discord.Member, data: EqToggle) -> Done:
    return await _done(guild, controls.set_eq(guild, member, data.preset, data.enabled))


@post("/eq/reset", summary="Turn every equalizer preset off", status_code=200, responses=REFUSED)
async def reset_eq(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.reset_eq(guild, member))


@post("/queue/jump", summary="Play a queued track now", status_code=200, responses=REFUSED)
async def jump_to_track(guild: discord.Guild, member: discord.Member, data: QueuedTrack) -> Done:
    return await _done(guild, controls.jump(guild, member, data.index, data.identifier))


@post("/queue/autoplay/play", summary="Play one of autoplay's picks now", status_code=200, responses=REFUSED)
async def play_autoplay_pick(guild: discord.Guild, member: discord.Member, data: QueuedTrack) -> Done:
    return await _done(guild, controls.play_pick(guild, member, data.index, data.identifier))


@post("/queue/autoplay/add", summary="Move one of autoplay's picks into the queue", status_code=200, responses=REFUSED)
async def queue_autoplay_pick(guild: discord.Guild, member: discord.Member, data: QueuedTrack) -> Done:
    return await _done(guild, controls.queue_pick(guild, member, data.index, data.identifier))


@post(
    "/queue/autoplay/refresh",
    summary="Swap every one of autoplay's picks for new ones",
    status_code=200,
    responses=REFUSED,
)
async def refresh_autoplay(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.refresh_picks(guild, member))


@post("/queue/remove", summary="Remove a queued track", status_code=200, responses=REFUSED)
async def remove_track(guild: discord.Guild, member: discord.Member, data: QueuedTrack) -> Done:
    return await _done(guild, controls.remove(guild, member, data.index, data.identifier))


@post("/queue/move", summary="Move a queued track", status_code=200, responses=REFUSED)
async def move_track(guild: discord.Guild, member: discord.Member, data: QueueMove) -> Done:
    return await _done(guild, controls.move(guild, member, data.index, data.to, data.identifier))


@post("/queue/clear", summary="Clear the queue", status_code=200, responses=REFUSED)
async def clear_queue(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.clear_queue(guild, member))


@post("/queue/reverse", summary="Reverse the queue", status_code=200, responses=REFUSED)
async def reverse_queue(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.reverse_queue(guild, member))


@post("/queue/sort", summary="Sort the queue, shortest first", status_code=200, responses=REFUSED)
async def sort_queue(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.sort_queue(guild, member))


@post("/queue/dedupe", summary="Remove duplicate tracks from the queue", status_code=200, responses=REFUSED)
async def dedupe_queue(guild: discord.Guild, member: discord.Member) -> Done:
    return await _done(guild, controls.dedupe_queue(guild, member))


@post("/queue/remove-requester", summary="Remove every track one member queued", status_code=200, responses=REFUSED)
async def remove_requester_tracks(guild: discord.Guild, member: discord.Member, data: Requester) -> Done:
    return await _done(guild, controls.remove_requested_by(guild, member, int(data.user_id)))


def _refused(request: Request, exc: MusicError) -> Response[Problem]:
    client: Client | None = request.app.state.client
    guild = client.get_guild(int(request.path_params["guild_id"])) if client else None
    detail = resolve.plain(guild, str(exc)) if guild else str(exc)
    return Response(Problem(detail=detail), status_code=409 if isinstance(exc, QueueChanged) else 422)


router = Router(
    "/guilds/{guild_id:str}/music",
    tags=["Music"],
    dependencies={
        "guild": Provide(provide_member_guild, sync_to_thread=False),
        "member": Provide(provide_member, sync_to_thread=False),
    },
    exception_handlers={MusicError: _refused},
    route_handlers=[
        music_player,
        music_queue,
        music_queue_page,
        music_queue_requesters,
        music_history,
        search_music,
        voice_stats,
        music_suggestions,
        catalog_search,
        catalog_artist,
        catalog_album,
        catalog_playlist,
        catalog_explore,
        catalog_charts,
        catalog_featured,
        server_songs,
        saved_queue,
        saved_queue_tracks,
        resume_saved_queue,
        clear_saved_queue,
        play_query,
        replay_track,
        eq_presets,
        pause_player,
        stop_player,
        skip_track,
        previous_track,
        seek_track,
        set_volume,
        set_loop,
        set_shuffle,
        set_autoplay,
        set_eq,
        reset_eq,
        jump_to_track,
        play_autoplay_pick,
        queue_autoplay_pick,
        refresh_autoplay,
        remove_track,
        move_track,
        clear_queue,
        reverse_queue,
        sort_queue,
        dedupe_queue,
        remove_requester_tracks,
    ],
)
