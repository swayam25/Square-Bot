import discord
from square.db import cache
from square.music.core import SquarePlayer

MAX_ROLES = 5


def listeners(player: SquarePlayer) -> list[discord.Member]:
    """
    Members the player plays to: everyone in its voice channel except bots and the deafened.

    The deafened can't vote either, so they never block a vote and the tally can't need fewer votes than it has.
    """
    if not player.connected:
        return []
    return [m for m in player.channel.members if not m.bot and m.voice and not (m.voice.deaf or m.voice.self_deaf)]


def votes_needed(listener_count: int) -> int:
    """
    Votes to carry a skip: everyone listening, the caller included.

    At least one, so an empty channel can't return a zero threshold.
    """
    return max(1, listener_count)


def is_dj(member: discord.Member, player: SquarePlayer | None = None) -> bool:
    """
    Whether a member may use DJ-only controls.

    - Server managers always can, and everyone while DJ mode is off.
    - DJ roles widen that, so DJ mode with no roles leaves managers only.
    - A member listening alone always can.
    """
    if member.guild_permissions.manage_guild:
        return True
    settings = cache.get(member.guild.id)
    if not settings.dj_mode:
        return True
    # Resolve against live roles so a deleted role, whose row outlives it, can't hand anyone DJ rights.
    role_ids = [role_id for role_id in settings.dj_roles if member.guild.get_role(role_id)]
    if any(role.id in role_ids for role in member.roles):
        return True
    return player is not None and listeners(player) == [member]
