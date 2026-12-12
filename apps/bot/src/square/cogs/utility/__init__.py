import discord
import json
from discord.commands import message_command
from io import BytesIO
from square.core import Client
from square.core.cog import Cog
from square.utils import check


class Utility(Cog, name="Utility", description="See the raw data behind Discord objects.", order=14):
    def __init__(self, client: Client):
        self.client = client

    @message_command(name="View JSON", **check.USER_INSTALL)
    async def view_json(self, ctx: discord.ApplicationContext, message: discord.Message):
        """Sends the raw API data of a message as a JSON file."""
        # Discord sends the message's raw API object with the interaction, so no extra request is needed
        raw = ctx.interaction.data["resolved"]["messages"][str(message.id)]  # type: ignore
        payload = json.dumps(raw, indent=2, ensure_ascii=False).encode()
        await ctx.respond(file=discord.File(BytesIO(payload), filename="message.json"))


def setup(client: Client):
    client.add_cog(Utility(client))
