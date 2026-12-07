import asyncio
import random
import re
import sonolink
from dataclasses import dataclass
from sonolink.models import Playable, Playlist
from square.music import artwork
from square.music.core import SquarePlayer, youtube_twin
from square.music.history import history_tracks

MIX = "https://www.youtube.com/watch?v={identifier}&list=RD{identifier}"
SIMILAR_LIMIT = 16
ARTIST_LIMIT = 10
REFRESH_TRIES = 3
_TOPIC = re.compile(r"\s+-\s+Topic$", re.IGNORECASE)
_BRACKETS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")


@dataclass(frozen=True, slots=True)
class Suggestions:
    artist: str | None
    by_artist: list[Playable]
    similar: list[Playable]


def artist_of(track: Playable) -> str:
    return _TOPIC.sub("", track.author.split(",")[0]).strip()


def _title_keys(track: Playable) -> set[str]:
    """The title without bracketed parts, alone and as "Artist - Title", the way YouTube uploads name songs."""
    title = _BRACKETS.sub("", track.title).casefold().strip()
    return {title, f"{artist_of(track).casefold()} - {title}"}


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


async def _nothing() -> list[Playable]:
    return []


async def _fetch(player: SquarePlayer, track: Playable) -> Suggestions:
    node = player.node
    artist = artist_of(track) or None
    seed = track.identifier if track.source_name == "youtube" else await youtube_twin(node, track)
    mix, songs = await asyncio.gather(
        _load(node, MIX.format(identifier=seed)) if seed else _nothing(),
        _load(node, artist, sonolink.TrackSourceType.YOUTUBE_MUSIC) if artist else _nothing(),
    )
    if mix is None and songs is None:
        raise ConnectionError("No suggestions: the node failed both lookups")
    name = (artist or "").casefold()
    by_artist = [
        song for song in songs or [] if (other := artist_of(song).casefold()) and (other in name or name in other)
    ]
    return Suggestions(artist=artist, by_artist=by_artist, similar=mix or [])


async def suggestions(player: SquarePlayer) -> Suggestions | None:
    """
    The song's YouTube radio and an artist search, loaded once per song.

    Anything playing, queued, picked or played is left out on every read, by ID and by `_title_keys`, so a copy from
    another source drops too.
    """
    track = player.current
    if track is None or track.is_stream:
        return None
    if player.suggesting is None or player.suggesting[0] != track.identifier:
        player.suggesting = (track.identifier, asyncio.create_task(_fetch(player, track)))
    key, task = player.suggesting
    try:
        found = await asyncio.shield(task)
    except Exception:
        if player.suggesting and player.suggesting[0] == key:
            player.suggesting = None
        raise

    seen = [track, *player.queue, *player.queue.autoplay_tracks, *history_tracks(player)]
    ids = {song.identifier for song in seen}
    titles = {key for song in seen for key in _title_keys(song)}

    def fresh(songs: list[Playable], limit: int, taken: set[str]) -> list[Playable]:
        kept: list[Playable] = []
        for song in songs:
            keys = _title_keys(song)
            if song.identifier in ids or song.identifier in taken or keys & titles:
                continue
            taken.add(song.identifier)
            titles.update(keys)
            kept.append(song)
            if len(kept) == limit:
                break
        return kept

    taken: set[str] = set()
    by_artist = fresh(found.by_artist, ARTIST_LIMIT, taken)
    return Suggestions(artist=found.artist, by_artist=by_artist, similar=fresh(found.similar, SIMILAR_LIMIT, taken))


async def new_picks(player: SquarePlayer, count: int) -> list[Playable]:
    """From the YouTube radios of random current picks, leaving out what `suggestions` does and anything offered before."""
    picks = player.queue.autoplay_tracks
    seen = [*player.queue, *picks, *history_tracks(player)]
    if player.current:
        seen.append(player.current)
    ids = {song.identifier for song in seen}
    titles = {key for song in seen for key in _title_keys(song)}
    handler = player._autoplay_handler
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
