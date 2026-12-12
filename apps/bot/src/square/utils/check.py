import discord
from discord.ext import commands
from square.utils import config
from typing import Any

# Spread into a top-level command so it also works from a user install: any server, DMs and group DMs
ANYWHERE: dict[str, Any] = {
    "integration_types": {discord.IntegrationType.guild_install, discord.IntegrationType.user_install},
    "contexts": {
        discord.InteractionContextType.guild,
        discord.InteractionContextType.bot_dm,
        discord.InteractionContextType.private_channel,
    },
}
# Like `ANYWHERE`, but only for people who added the bot to their account, never for a server that added it
USER_INSTALL: dict[str, Any] = {**ANYWHERE, "integration_types": {discord.IntegrationType.user_install}}


class NotAuthorized(commands.CheckFailure):
    pass


class NotInServer(commands.CheckFailure):
    pass


def is_owner():
    async def check_func(ctx: discord.ApplicationContext | commands.Context) -> bool:
        if ctx.author.id != config.owner_id:
            raise NotAuthorized()
        return True

    return commands.check(check_func)


async def bot_in_server(ctx: discord.ApplicationContext | commands.Context) -> bool:
    """
    For `ANYWHERE` commands that need the bot in the server: `@commands.check(check.bot_in_server)`.

    User installs run where `ctx.guild` is a bare stand-in.
    """
    if ctx.guild is None:
        raise commands.NoPrivateMessage()
    if ctx.bot.get_guild(ctx.guild.id) is None:
        raise NotInServer()
    return True
