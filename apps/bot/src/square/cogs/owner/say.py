import asyncio
import discord
import re
from contextlib import suppress
from discord.ext import commands
from io import BytesIO
from square.core import Client
from square.core.cog import Cog
from square.core.view import error_view
from square.utils import check

REPEAT_MAX = 20

_OPTIONS = re.compile(r"(?:x\d+(?:\s+|$)|<#\d+>\s*)*")


class Say(Cog):
    def __init__(self, client: Client):
        self.client = client

    @commands.command(name="say", hidden=True)
    @check.is_owner()
    async def say(self, ctx: commands.Context, *, text: str = ""):
        """Sends a message as the bot: `say x3 #general #chat Hello!`."""
        match = _OPTIONS.match(text)
        options = match[0] if match else ""
        text = text[len(options) :]
        if not text and not ctx.message.attachments:
            return
        repeat = re.search(r"\bx(\d+)", options)
        times = int(repeat[1]) if repeat else 1
        if not 1 <= times <= REPEAT_MAX:
            raise commands.BadArgument(f"I can repeat a message 1 to {REPEAT_MAX} times.")
        channels = {int(id) for id in re.findall(r"<#(\d+)>", options)} or {ctx.channel.id}
        reference = ctx.message.reference
        # Discord lists the replied-to author as mentioned only when the reply's @ toggle is on
        ping = bool(reference) and getattr(reference.resolved, "author", None) in ctx.message.mentions

        # Read before the delete, which takes the attachments with it
        uploads = [(await attachment.read(), attachment.filename) for attachment in ctx.message.attachments]
        with suppress(discord.Forbidden, discord.NotFound):
            await ctx.message.delete()

        async def send(channel_id: int) -> str | None:
            channel = self.client.get_partial_messageable(channel_id)
            try:
                for _ in range(times):
                    await channel.send(  # type: ignore
                        text,
                        files=[discord.File(BytesIO(data), name) for data, name in uploads],
                        reference=reference if channel_id == ctx.channel.id else None,
                        mention_author=ping,
                        allowed_mentions=discord.AllowedMentions.all(),
                    )
            except discord.HTTPException as error:
                return f"<#{channel_id}>: {error.text or error}"

        failed = [failure for failure in await asyncio.gather(*map(send, channels)) if failure]
        if failed:
            await ctx.send(view=error_view("I couldn't send everything.\n" + "\n".join(failed)))
