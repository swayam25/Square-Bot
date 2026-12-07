"""
YouTube covers at full size.

Radios and playlists carry the 320x180 thumbnail. Most videos also have the 1280x720 one, and YouTube answers 404 when
one doesn't, so each video is checked once and the answer kept. The sizes between are letterboxed.
"""

import aiohttp
import asyncio
import re
from collections import OrderedDict
from collections.abc import Iterable
from sonolink.models import Playable

_THUMBNAIL = re.compile(r"^https://i\.ytimg\.com/vi/([\w-]{11})/(\w+)\.jpg$")
_FULL = "https://i.ytimg.com/vi/{video}/maxresdefault.jpg"
_KEEP = 5000
_CHECKS_AT_ONCE = 16
# Checks still running after this finish in the background
_WAIT_S = 2

_best: OrderedDict[str, str | None] = OrderedDict()
_session: aiohttp.ClientSession | None = None
_background: set[asyncio.Task] = set()


def cover(track: Playable) -> str | None:
    url = track.artwork
    if url and (match := _THUMBNAIL.match(url)):
        return _best.get(match[1]) or url
    return url


async def _check(video: str, limit: asyncio.Semaphore) -> None:
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5))
    url = _FULL.format(video=video)
    async with limit:
        try:
            async with _session.head(url) as response:
                found = response.status == 200
        except aiohttp.ClientError, TimeoutError:
            return  # Not kept, so the next load asks again
    _best[video] = url if found else None
    while len(_best) > _KEEP:
        _best.popitem(last=False)


async def _check_all(videos: list[str], limit: asyncio.Semaphore) -> None:
    await asyncio.gather(*(_check(video, limit) for video in videos))


async def upgrade(tracks: Iterable[Playable]) -> None:
    videos = list(
        dict.fromkeys(
            match[1]
            for track in tracks
            if track.artwork
            and (match := _THUMBNAIL.match(track.artwork))
            and match[2] != "maxresdefault"
            and match[1] not in _best
        )
    )
    if not videos:
        return
    task = asyncio.create_task(_check_all(videos, asyncio.Semaphore(_CHECKS_AT_ONCE)))
    _background.add(task)
    task.add_done_callback(_background.discard)
    await asyncio.wait([task], timeout=_WAIT_S)
