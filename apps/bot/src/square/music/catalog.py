"""
YouTube Music's catalog: search, artist, album and playlist pages, charts, explore and moods.

- Read through `ytmusicapi`, unofficial and signed out, so YouTube changes can break it. Failures surface as
  `CatalogError`.
- Playback never goes through here: picks play by their link through Lavalink.
"""

import asyncio
import logging
import re
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal
from ytmusicapi import YTMusic

log = logging.getLogger(__name__)

SearchKind = Literal["all", "songs", "videos", "albums", "artists", "playlists"]
SEARCH_LIMIT = 20
PLAYLIST_LIMIT = 100
ART_SIZE = 544
BANNER_WIDTH = 1440
CHART_SONGS = 10
FEATURED_LIMIT = 40
RADIO_LIMIT = 50
GLOBAL = "ZZ"  # YouTube Music's code for the worldwide charts
# The chart the home lists songs from, by title since YouTube Music gives charts no kind. The first one found wins
_TOP_CHARTS = ("Top 100 Music Videos", "Daily Top Music Videos")

# YouTube Music's own playlists carry this author, dropped to keep the source out of sight.
_HOUSE_AUTHOR = "YouTube Music"

_SONG_URL = "https://music.youtube.com/watch?v={id}"
_LIST_URL = "https://music.youtube.com/playlist?list={id}"
# Google's image server sizes by the `=` suffix. Search gives 60-120px, so cards ask for ART_SIZE. Undocumented, but
# YouTube Music does the same.
_SIZED = re.compile(r"=(?:w\d+-h\d+|s\d+)[^=/]*$")
_CLOCK = re.compile(r"^(?:(\d+):)?(\d+):(\d+)$")

_TTL_S = {
    "search": 15 * 60,
    "artist": 6 * 3600,
    "album": 24 * 3600,
    "playlist": 3600,
    "charts": 3600,
    "explore": 3600,
    "moods": 24 * 3600,
    "featured": 6 * 3600,
    "radio": 3600,
    "related": 6 * 3600,
}
_KEEP = 512


class CatalogError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Ref:
    id: str | None
    name: str


@dataclass(frozen=True, slots=True)
class Song:
    id: str
    title: str
    artists: list[Ref]
    album: Ref | None
    length_ms: int
    artwork_url: str | None
    explicit: bool
    video: bool  # A music video or an upload rather than the audio track

    @property
    def url(self) -> str:
        return _SONG_URL.format(id=self.id)


@dataclass(frozen=True, slots=True)
class Album:
    id: str
    title: str
    kind: str  # "Album", "Single" or "EP", as YouTube Music labels it
    artists: list[Ref]
    year: str | None
    artwork_url: str | None
    playlist_id: str | None
    explicit: bool


@dataclass(frozen=True, slots=True)
class Artist:
    id: str
    name: str
    artwork_url: str | None
    subscribers: str | None


@dataclass(frozen=True, slots=True)
class PlaylistCard:
    id: str
    title: str
    author: str | None
    track_count: int | None
    artwork_url: str | None


@dataclass(frozen=True, slots=True)
class TopResult:
    song: Song | None = None
    album: Album | None = None
    artist: Artist | None = None
    playlist: PlaylistCard | None = None


@dataclass(frozen=True, slots=True)
class SearchPage:
    top: TopResult | None
    songs: list[Song]
    videos: list[Song]
    albums: list[Album]
    artists: list[Artist]
    playlists: list[PlaylistCard]


@dataclass(frozen=True, slots=True)
class ArtistPage:
    id: str
    name: str
    banner_url: str | None
    description: str | None
    subscribers: str | None
    audience: str | None  # Monthly audience, as YouTube Music words it
    songs: list[Song]
    songs_playlist_id: str | None  # Every song of theirs, which Play queues
    albums: list[Album]
    singles: list[Album]
    videos: list[Song]
    related: list[Artist]


@dataclass(frozen=True, slots=True)
class AlbumPage:
    album: Album
    description: str | None
    duration: str | None
    track_count: int
    tracks: list[Song]


@dataclass(frozen=True, slots=True)
class PlaylistPage:
    playlist: PlaylistCard
    description: str | None
    duration: str | None
    tracks: list[Song]  # The first PLAYLIST_LIMIT; Play queues them all


@dataclass(frozen=True, slots=True)
class ChartArtist:
    artist: Artist
    rank: int | None
    trend: Literal["up", "down", "neutral"] | None


@dataclass(frozen=True, slots=True)
class Charts:
    region: str
    regions: list[str]  # Every code `charts` takes, GLOBAL included
    top: PlaylistCard | None
    top_songs: list[Song]  # The first CHART_SONGS of `top`
    playlists: list[PlaylistCard]
    artists: list[ChartArtist]


@dataclass(frozen=True, slots=True)
class Related:
    artist: Ref | None  # The song's own first artist
    radio: list[Song]  # Starts with the song itself
    songs: list[Song]
    artists: list[Artist]


@dataclass(frozen=True, slots=True)
class MoodGroup:
    title: str  # "Moods & moments" or "Genres", as YouTube Music words it
    moods: list[str]


@dataclass(frozen=True, slots=True)
class Explore:
    new_releases: list[Album]
    trending: list[Song]
    trending_playlist_id: str | None
    moods: list[MoodGroup]


# Expiring, failures never kept, and one fetch per key at a time however many ask
_cache: OrderedDict[str, tuple[float, Any]] = OrderedDict()
_inflight: dict[str, asyncio.Task[Any]] = {}


async def _cached[T](kind: str, key: str, fetch: Callable[[YTMusic], T]) -> T:
    full = f"{kind}:{key}"
    if (hit := _cache.get(full)) and hit[0] > time.monotonic():
        _cache.move_to_end(full)
        return hit[1]
    task = _inflight.get(full)
    if task is None:
        task = asyncio.create_task(_fetch(full, fetch))
        _inflight[full] = task
        task.add_done_callback(lambda _: _inflight.pop(full, None))
    value = await asyncio.shield(task)
    _cache[full] = (time.monotonic() + _TTL_S[kind], value)
    _cache.move_to_end(full)
    while len(_cache) > _KEEP:
        _cache.popitem(last=False)
    return value


async def _fetch[T](full: str, fetch: Callable[[YTMusic], T]) -> T:
    try:
        # `ytmusicapi` blocks, and a client per call keeps threads off one shared session
        return await asyncio.to_thread(lambda: fetch(YTMusic()))
    except Exception as err:
        log.warning("YouTube Music failed on %s: %s %.200s", full, type(err).__name__, err)
        raise CatalogError from err


def _art(thumbnails: list[dict] | None) -> str | None:
    sized = sorted((t for t in thumbnails or [] if t.get("url")), key=lambda t: t.get("width") or 0)
    if not sized:
        return None
    best = next((t for t in sized if (t.get("width") or 0) >= ART_SIZE), sized[-1])
    url = best["url"]
    if best.get("width") == best.get("height") and (best.get("width") or 0) < ART_SIZE and _SIZED.search(url):
        return _SIZED.sub(f"=w{ART_SIZE}-h{ART_SIZE}-l90-rj", url)
    return url


def _banner(thumbnails: list[dict] | None) -> str | None:
    wide = sorted((t for t in thumbnails or [] if t.get("url")), key=lambda t: t.get("width") or 0)
    return next((t["url"] for t in wide if (t.get("width") or 0) >= BANNER_WIDTH), wide[-1]["url"] if wide else None)


def _length_ms(item: dict) -> int:
    if seconds := item.get("duration_seconds"):
        return int(seconds) * 1000
    # Radio tracks word their length under `length`
    if (clock := _CLOCK.match(item.get("duration") or item.get("length") or "")) is None:
        return 0
    hours, minutes, seconds = (int(part or 0) for part in clock.groups())
    return (hours * 3600 + minutes * 60 + seconds) * 1000


def _refs(items: list[dict] | None) -> list[Ref]:
    return [Ref(id=item.get("id"), name=item["name"]) for item in items or [] if item.get("name")]


def _song(item: dict, *, album: Album | None = None) -> Song | None:
    if not item.get("videoId") or not item.get("title") or item.get("isAvailable") is False:
        return None
    ref = item.get("album")
    if isinstance(ref, dict) and ref.get("name"):
        on = Ref(id=ref.get("id"), name=ref["name"])
    else:
        # An album's own tracks only name it, so they point back at the album being read
        on = Ref(id=album.id, name=album.title) if album else None
    return Song(
        id=item["videoId"],
        title=item["title"],
        artists=_refs(item.get("artists")) or (album.artists if album else []),
        album=on,
        length_ms=_length_ms(item),
        artwork_url=_art(item.get("thumbnails") or item.get("thumbnail")) or (album.artwork_url if album else None),
        explicit=bool(item.get("isExplicit")),
        video=item.get("videoType") not in (None, "MUSIC_VIDEO_TYPE_ATV"),
    )


def _album(item: dict) -> Album | None:
    if not item.get("browseId") or not item.get("title"):
        return None
    return Album(
        id=item["browseId"],
        title=item["title"],
        kind=item.get("type") or "Album",
        artists=_refs(item.get("artists")),
        year=item.get("year"),
        artwork_url=_art(item.get("thumbnails")),
        playlist_id=item.get("audioPlaylistId") or item.get("playlistId"),
        explicit=bool(item.get("isExplicit")),
    )


def _artist(item: dict) -> Artist | None:
    # Search rows name the artist under `artist`, related ones under `title`, and a top result only in `artists`
    refs = _refs(item.get("artists"))
    name = item.get("artist") or item.get("title") or (refs[0].name if refs else None)
    browse_id = item.get("browseId") or (refs[0].id if refs else None)
    if not browse_id or not name:
        return None
    return Artist(
        id=browse_id, name=name, artwork_url=_art(item.get("thumbnails")), subscribers=item.get("subscribers")
    )


def _playlist_id(browse_id: str) -> str:
    return browse_id.removeprefix("VL")


def _author(name: object) -> str | None:
    return name if isinstance(name, str) and name and name != _HOUSE_AUTHOR else None


def _playlist(item: dict) -> PlaylistCard | None:
    browse_id = item.get("browseId") or item.get("playlistId")
    if not browse_id or not item.get("title"):
        return None
    count = item.get("itemCount")
    return PlaylistCard(
        id=_playlist_id(browse_id),
        title=item["title"],
        author=_author(item.get("author")),
        track_count=int(count) if isinstance(count, int) or (isinstance(count, str) and count.isdigit()) else None,
        artwork_url=_art(item.get("thumbnails")),
    )


def _keep[T](items: list[dict], parse: Callable[[dict], T | None]) -> list[T]:
    """Parses the items YouTube Music sent, dropping the ones that don't parse and repeats, which it does send."""
    kept: list[T] = []
    seen: set[str] = set()
    for item in items:
        if (found := parse(item)) is None:
            continue
        if key := _key(found):
            if key in seen:
                continue
            seen.add(key)
        kept.append(found)
    return kept


def _key(found: object) -> str | None:
    match found:
        case Song() | Album() | Artist() | PlaylistCard():
            return found.id
        case ChartArtist():
            return found.artist.id
    return None


def _top(item: dict) -> TopResult | None:
    match item.get("resultType"):
        case "song" | "video":
            return TopResult(song=found) if (found := _song(item)) else None
        case "album":
            return TopResult(album=found) if (found := _album(item)) else None
        case "artist":
            return TopResult(artist=found) if (found := _artist(item)) else None
        case "playlist":
            return TopResult(playlist=found) if (found := _playlist(item)) else None
    return None


def _search_page(items: list[dict], kind: SearchKind) -> SearchPage:
    def of(result_type: str) -> list[dict]:
        return [
            item for item in items if item.get("resultType") == result_type and item.get("category") != "Top result"
        ]

    top = next((item for item in items if item.get("category") == "Top result"), None) if kind == "all" else None
    return SearchPage(
        top=_top(top) if top else None,
        songs=_keep(of("song"), _song),
        videos=_keep(of("video"), _song),
        albums=_keep(of("album"), _album),
        artists=_keep(of("artist"), _artist),
        playlists=_keep(of("playlist"), _playlist),
    )


async def search(query: str, kind: SearchKind = "all") -> SearchPage:
    query = query.strip()
    items = await _cached(
        "search",
        f"{kind}:{query.casefold()}",
        lambda yt: yt.search(query) if kind == "all" else yt.search(query, filter=kind, limit=SEARCH_LIMIT),
    )
    return _search_page(items, kind)


async def artist(browse_id: str) -> ArtistPage:
    data = await _cached("artist", browse_id, lambda yt: yt.get_artist(browse_id))

    def section(key: str) -> list[dict]:
        return (data.get(key) or {}).get("results") or []

    songs = data.get("songs") or {}
    return ArtistPage(
        id=data.get("channelId") or browse_id,
        name=data.get("name") or "",
        banner_url=_banner(data.get("thumbnails")),
        description=data.get("description"),
        subscribers=data.get("subscribers"),
        audience=data.get("monthlyListeners"),
        songs=_keep(section("songs"), _song),
        songs_playlist_id=_playlist_id(songs["browseId"]) if songs.get("browseId") else None,
        albums=_keep(section("albums"), _album),
        singles=_keep(section("singles"), _album),
        videos=_keep(section("videos"), _song),
        related=_keep(section("related"), _artist),
    )


async def album(browse_id: str) -> AlbumPage:
    data = await _cached("album", browse_id, lambda yt: yt.get_album(browse_id))
    card = Album(
        id=browse_id,
        title=data.get("title") or "",
        kind=data.get("type") or "Album",
        artists=_refs(data.get("artists")),
        year=data.get("year"),
        artwork_url=_art(data.get("thumbnails")),
        playlist_id=data.get("audioPlaylistId"),
        explicit=bool(data.get("isExplicit")),
    )
    tracks = _keep(data.get("tracks") or [], lambda item: _song(item, album=card))
    return AlbumPage(
        album=card,
        description=data.get("description"),
        duration=data.get("duration"),
        track_count=data.get("trackCount") or len(tracks),
        tracks=tracks,
    )


async def playlist(playlist_id: str) -> PlaylistPage:
    playlist_id = _playlist_id(playlist_id)
    data = await _cached("playlist", playlist_id, lambda yt: yt.get_playlist(playlist_id, limit=PLAYLIST_LIMIT))
    author = data.get("author")
    tracks = _keep(data.get("tracks") or [], _song)[:PLAYLIST_LIMIT]
    return PlaylistPage(
        playlist=PlaylistCard(
            id=playlist_id,
            title=data.get("title") or "",
            author=_author(author.get("name") if isinstance(author, dict) else author),
            track_count=data.get("trackCount") or len(tracks),
            artwork_url=_art(data.get("thumbnails")),
        ),
        description=data.get("description"),
        duration=data.get("duration"),
        tracks=tracks,
    )


def _chart_artist(item: dict) -> ChartArtist | None:
    if (found := _artist(item)) is None:
        return None
    rank = item.get("rank")
    trend = item.get("trend")
    return ChartArtist(
        artist=found,
        rank=int(rank) if isinstance(rank, str) and rank.isdigit() else None,
        trend=trend if trend in ("up", "down", "neutral") else None,
    )


async def charts(region: str = GLOBAL) -> Charts:
    data = await _cached("charts", region, lambda yt: yt.get_charts(region))
    # Some countries add genre or language charts beside the main ones
    lists = [item for key in ("videos", "genres", "languages") for item in data.get(key) or []]
    cards = _keep(lists, _playlist)
    top = next((card for prefix in _TOP_CHARTS for card in cards if card.title.startswith(prefix)), None)
    top = top or (cards[0] if cards else None)
    regions = list((data.get("countries") or {}).get("options") or [GLOBAL])
    return Charts(
        # A country without charts gets the worldwide ones, so it's reported as such
        region=region if region in regions else GLOBAL,
        regions=regions,
        top=top,
        top_songs=(await playlist(top.id)).tracks[:CHART_SONGS] if top else [],
        playlists=cards,
        artists=_keep(data.get("artists") or [], _chart_artist),
    )


async def explore() -> Explore:
    """New releases, trending and moods. YouTube Music picks them by where the bot's IP is and ignores a location."""
    data, groups = await asyncio.gather(
        _cached("explore", "", lambda yt: yt.get_explore()),
        _cached("moods", "", lambda yt: yt.get_mood_categories()),
    )
    trending = data.get("trending") or {}
    return Explore(
        new_releases=_keep(data.get("new_releases") or [], _album),
        trending=_keep(trending.get("items") or [], _song),
        trending_playlist_id=_playlist_id(trending["playlist"]) if trending.get("playlist") else None,
        moods=[
            MoodGroup(title=title, moods=[item["title"] for item in items if item.get("title")])
            for title, items in groups.items()
        ],
    )


async def featured(mood: str) -> list[PlaylistCard]:
    """
    YouTube Music's featured playlists for a mood or genre, found by name.

    Its own mood pages crash `ytmusicapi` 1.12.4 (35 of 50 on 2026-12-08).
    """
    mood = mood.strip()
    items = await _cached(
        "featured",
        mood.casefold(),
        lambda yt: yt.search(mood, filter="featured_playlists", limit=FEATURED_LIMIT),
    )
    return _keep(items, _playlist)


async def related(video_id: str) -> Related:
    """
    A song's radio, plus related songs and artists.

    Sections are titled in words, so they're told apart by shape: songs have `videoId` ("Other performances" also
    `views`), artists `browseId` and `subscribers`.
    """
    watch = await _cached("radio", video_id, lambda yt: yt.get_watch_playlist(videoId=video_id, limit=RADIO_LIMIT))
    radio = _keep(watch.get("tracks") or [], _song)
    browse_id = watch.get("related")
    sections = await _cached("related", browse_id, lambda yt: yt.get_song_related(browse_id)) if browse_id else []
    songs: list[Song] = []
    artists: list[Artist] = []
    for section in sections:
        items = section.get("contents")
        if not isinstance(items, list) or not items or not isinstance(items[0], dict):
            continue
        first = items[0]
        if not songs and first.get("videoId") and "views" not in first:
            songs = _keep(items, _song)
        elif not artists and first.get("browseId") and "subscribers" in first:
            artists = _keep(items, _artist)
    seed = next((song for song in radio if song.id == video_id), None)
    return Related(artist=seed.artists[0] if seed and seed.artists else None, radio=radio, songs=songs, artists=artists)


def list_url(playlist_id: str) -> str:
    return _LIST_URL.format(id=playlist_id)
