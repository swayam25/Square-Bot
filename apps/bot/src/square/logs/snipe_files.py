"""Storage holds a snipe's files only while the snipe is in its channel's ring. Snipes live in RAM, so startup wipes them all."""

import logging
from collections.abc import AsyncIterator
from square.utils import storage

log = logging.getLogger(__name__)

AREA = "snipes"


def _key(guild_id: int, channel_id: int, message_id: int, index: int) -> str:
    return storage.key(guild_id, AREA, channel_id, message_id, index)


def _prefix(guild_id: int, channel_id: int, message_id: int | None = None) -> str:
    return storage.prefix(guild_id, AREA, channel_id, *([] if message_id is None else [message_id]))


async def keep(guild_id: int, channel_id: int, message_id: int, files: dict[int, tuple[str, bytes]]) -> bool:
    """Stores a deleted message's files by their index in it. False, with nothing kept, when storage failed."""
    try:
        for index, (name, raw) in files.items():

            async def chunks(raw: bytes = raw) -> AsyncIterator[bytes]:
                yield raw

            await storage.put(_key(guild_id, channel_id, message_id, index), chunks(), *storage.describe(None, name))
    except storage.ERRORS:
        log.warning("Couldn't store the files of deleted message %s", message_id, exc_info=True)
        await drop(guild_id, channel_id, message_id)
        return False
    return True


async def load(guild_id: int, channel_id: int, message_id: int, index: int) -> bytes | None:
    try:
        found = await storage.get(_key(guild_id, channel_id, message_id, index))
        return b"".join([chunk async for chunk in found.chunks]) if found else None
    except storage.ERRORS:
        log.warning("Couldn't read a file of deleted message %s", message_id, exc_info=True)
        return None


async def drop(guild_id: int, channel_id: int, message_id: int | None = None) -> None:
    """Deletes one message's files, or the whole channel's without `message_id`."""
    try:
        await storage.delete_prefix(_prefix(guild_id, channel_id, message_id))
    except storage.ERRORS:
        log.warning("Couldn't delete the snipe files of channel %s, the next startup will", channel_id, exc_info=True)


async def sweep() -> None:
    try:
        for guild_id in await storage.guilds():
            await storage.delete_prefix(storage.prefix(guild_id, AREA))
    except storage.ERRORS:
        log.warning("Couldn't sweep the snipe files", exc_info=True)
