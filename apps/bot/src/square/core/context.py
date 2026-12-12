import discord
from discord.ext import commands
from square.core import Client


class GuildContext(discord.ApplicationContext):
    """Type-only `ApplicationContext` for guild-only commands. `ANYWHERE` commands keep the plain one."""

    bot: Client
    guild: discord.Guild
    guild_id: int
    channel_id: int
    user: discord.Member
    author: discord.Member  # type: ignore
    me: discord.Member


def guild_member(interaction: discord.Interaction) -> tuple[discord.Guild, discord.Member]:
    guild, user = interaction.guild, interaction.user
    if guild is None or not isinstance(user, discord.Member):
        raise commands.NoPrivateMessage()
    return guild, user
