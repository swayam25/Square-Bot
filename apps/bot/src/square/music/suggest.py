import asyncio
import random
import re
import sonolink
from dataclasses import dataclass
from sonolink.models import Playable, Playlist
from square.music import artwork, catalog
from square.music.core import SquarePlayer, youtube_twin
from square.music.history import history_tracks

MIX = "https://www.youtube.com/watch?v={identifier}&list=RD{identifier}"
SIMILAR_LIMIT = 16
ARTIST_LIMIT = 10
ARTISTS_LIMIT = 12
REFRESH_TRIES = 3
_TOPIC = re.compile(r"\s+-\s+Topic$", re.IGNORECASE)
_BRACKETS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")


@dataclass(frozen=True, slots=True)
class Suggestions:
    artist: catalog.Ref | None
    by_artist: list[catalog.Song]
    similar: list[catalog.Song]
    artists: list[catalog.Artist]


def artist_of(track: Playable) -> str:
    return _TOPIC.sub("", track.author.split(",")[0]).strip()


def _keys(title: str, artist: str) -> set[str]:
    """The title without bracketed parts, alone and as "Artist - Title", the way YouTube uploads name songs."""
    title = _BRACKETS.sub("", title).casefold().strip()
    return {title, f"{artist.casefold()} - {title}"}


def _title_keys(track: Playable) -> set[str]:
    return _keys(track.title, artist_of(track))


def _song_keys(song: catalog.Song) -> set[str]:
    return _keys(song.title, song.artists[0].name if song.artists else "")


def _tracks(result: object) -> list[Playable]:
    if isinstance(result, Playlist):
        return list(result.tracks)
    return result if isinstance(result, list) else []


async def _load(
    node: sonolink.Node, query: str, source: sonolink.TrackSourceType | None = None
) -> list[Playable] | None:
    try:
        search = await node.search_track(query, source=source) if source else await node.search_track(query)
    except Exception:
        return None
    if search.is_error():
        return None
    tracks = _tracks(search.result)
    await artwork.upgrade(tracks)
    return tracks


async def _seed(track: Playable) -> str | None:
    """The YouTube Music ID to start from. A song from another source is looked up by its title and artist."""
    if track.source_name == "youtube":
        return track.identifier
    found = await catalog.search(f"{artist_of(track)} {track.title}", "songs")
    return found.songs[0].id if found.songs else None


async def _fetch(track: Playable) -> Suggestions:
    seed = await _seed(track)
    if seed is None:
        return Suggestions(artist=None, by_artist=[], similar=[], artists=[])
    related = await catalog.related(seed)
    artist = related.artist
    by_artist = (await catalog.artist(artist.id)).songs if artist and artist.id else []
    return Suggestions(
        artist=artist, by_artist=by_artist, similar=[*related.radio, *related.songs], artists=related.artists
    )


async def suggestions(player: SquarePlayer) -> Suggestions | None:
    """
    Radio, related songs and artists, and the artist's top songs for the current song, loaded once per song.

    What's playing, queued, picked or played is filtered on every read, by ID and title.
    """
    track = player.current
    if track is None or track.is_stream:
        return None
    if player.suggesting is None or player.suggesting[0] != track.identifier:
        player.suggesting = (track.identifier, asyncio.create_task(_fetch(track)))
    key, task = player.suggesting
    try:
        found = await asyncio.shield(task)
    except Exception:
        # Another request can clear or replace the fetch during the await
        if player.suggesting and player.suggesting[0] == key:  # type: ignore
            player.suggesting = None
        raise

    seen = [track, *player.queue, *player.queue.autoplay_tracks, *history_tracks(player)]
    ids = {song.identifier for song in seen}
    titles = {key for song in seen for key in _title_keys(song)}

    def fresh(songs: list[catalog.Song], limit: int, taken: set[str]) -> list[catalog.Song]:
        kept: list[catalog.Song] = []
        for song in songs:
            keys = _song_keys(song)
            if song.id in ids or song.id in taken or keys & titles:
                continue
            taken.add(song.id)
            titles.update(keys)
            kept.append(song)
            if len(kept) == limit:
                break
        return kept

    taken: set[str] = set()
    by_artist = fresh(found.by_artist, ARTIST_LIMIT, taken)
    return Suggestions(
        artist=found.artist,
        by_artist=by_artist,
        similar=fresh(found.similar, SIMILAR_LIMIT, taken),
        artists=found.artists[:ARTISTS_LIMIT],
    )


async def new_picks(player: SquarePlayer, count: int) -> list[Playable]:
    """From the YouTube radios of random current picks, leaving out what `suggestions` does and anything offered before."""
    picks = player.queue.autoplay_tracks
    seen = [*player.queue, *picks, *history_tracks(player)]
    if player.current:
        seen.append(player.current)
    ids = {song.identifier for song in seen}
    titles = {key for song in seen for key in _title_keys(song)}
    handler = player.autoplay_handler
    found: list[Playable] = []
    for pick in random.sample(picks, min(len(picks), REFRESH_TRIES)):
        seed = pick.identifier if pick.source_name == "youtube" else await youtube_twin(player.node, pick)
        mix = await _load(player.node, MIX.format(identifier=seed)) if seed else None
        for song in mix or []:
            keys = _title_keys(song)
            if song.identifier in ids or handler.offered(song.identifier) or keys & titles:
                continue
            ids.add(song.identifier)
            titles.update(keys)
            found.append(song)
        if len(found) >= count:
            break
    return found[:count]
