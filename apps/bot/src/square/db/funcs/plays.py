from .guild import fetch_guild_settings
from datetime import UTC, datetime, timedelta
from square.db.schema import GuildTable, SavedQueueTable, SongPlayTable
from tortoise.exceptions import IntegrityError
from tortoise.expressions import F
from typing import Any, Literal

# Per server: the songs played last and the most played are kept, the rest pruned once the table outgrows them
KEEP_RECENT = 500
KEEP_POPULAR = 100
PRUNE_SLACK = 50
SAVED_DAYS = 7


async def record_play(
    guild_id: int,
    *,
    identifier: str,
    source: str,
    title: str,
    author: str,
    uri: str | None,
    artwork_url: str | None,
    length_ms: int,
    is_stream: bool,
) -> None:
    """Counts one play of a song, keeping its details current. A race on the first play retries as an update."""
    guild = await fetch_guild_settings(guild_id)
    details: dict[str, Any] = {
        "source": source[:32],
        "title": title,
        "author": author,
        "uri": uri,
        "artwork_url": artwork_url,
        "length_ms": length_ms,
        "is_stream": is_stream,
        "last_played_at": datetime.now(UTC),
    }
    identifier = identifier[:255]
    for _ in range(2):
        if await SongPlayTable.filter(guild=guild, identifier=identifier).update(plays=F("plays") + 1, **details):
            return
        try:
            await SongPlayTable.create(guild=guild, identifier=identifier, plays=1, **details)
        except IntegrityError:
            continue
        await _prune(guild)
        return


async def _prune(guild: GuildTable) -> None:
    rows = SongPlayTable.filter(guild=guild)
    if await rows.count() <= KEEP_RECENT + PRUNE_SLACK:
        return
    recent = await rows.order_by("-last_played_at").limit(KEEP_RECENT).values_list("id", flat=True)
    popular = await rows.order_by("-plays", "-last_played_at").limit(KEEP_POPULAR).values_list("id", flat=True)
    await SongPlayTable.filter(guild=guild).exclude(id__in={*recent, *popular}).delete()


async def fetch_plays(guild_id: int, order: Literal["recent", "popular"], limit: int) -> list[SongPlayTable]:
    by = ("-last_played_at",) if order == "recent" else ("-plays", "-last_played_at")
    return await SongPlayTable.filter(guild__guild_id=guild_id).order_by(*by).limit(limit)


async def save_queue(guild_id: int, tracks: list[dict], reason: str) -> None:
    guild = await fetch_guild_settings(guild_id)
    await SavedQueueTable.update_or_create(
        defaults={"tracks": tracks, "reason": reason, "saved_at": datetime.now(UTC)}, guild=guild
    )


async def fetch_saved_queue(guild_id: int) -> SavedQueueTable | None:
    """The server's saved queue, unless it's older than SAVED_DAYS, which drops it."""
    saved = await SavedQueueTable.filter(guild__guild_id=guild_id).first()
    if saved and saved.saved_at < datetime.now(UTC) - timedelta(days=SAVED_DAYS):
        await saved.delete()
        return None
    return saved


async def drop_saved_queue(guild_id: int) -> bool:
    return bool(await SavedQueueTable.filter(guild__guild_id=guild_id).delete())
