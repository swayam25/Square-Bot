"""
Songs still queued when the player stopped on its own, kept so a member can resume them.

- Snapshotted on every `music_update`, since sonolink empties the queue before reporting an inactivity disconnect.
- Written on stop unless a member stopped it.
- One row per server, at most SAVED_LIMIT songs, gone after `SAVED_DAYS` or once resumed.
"""

import logging
import msgspec
from sonolink.models import Playlist
from sonolink.rest.schemas import PlaylistData
from square.core import Client
from square.db.funcs.plays import save_queue
from square.db.schema import SavedQueueTable
from square.music.core import SquarePlayer

log = logging.getLogger(__name__)

SAVED_LIMIT = 100
PLAYLIST_NAME = "the songs left from last time"


def remember(player: SquarePlayer) -> None:
    if not player.connected:
        return
    playing = [player.current] if player.current else []
    player.leftover = [*playing, *player.queue[: SAVED_LIMIT - len(playing)]]


async def save(player: SquarePlayer, reason: str) -> None:
    tracks, player.leftover = player.leftover, []
    if not tracks:
        return
    data = []
    for track in tracks:
        raw = msgspec.to_builtins(track.data)
        raw["userData"] = {}  # Holds the requester, and members stay out of the database
        data.append(raw)
    try:
        await save_queue(player.guild.id, data, reason)
    except Exception as exc:
        log.warning("Couldn't save the queue in %s: %s", player.guild.id, exc)


def as_playlist(client: Client, saved: SavedQueueTable) -> Playlist:
    data = msgspec.convert(
        {"info": {"name": PLAYLIST_NAME, "selectedTrack": -1}, "pluginInfo": {}, "tracks": saved.tracks}, PlaylistData
    )
    return Playlist(client=client.sonolink, data=data)
