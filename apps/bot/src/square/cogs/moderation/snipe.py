import discord
import io
from discord import ui
from discord.commands import option, slash_command
from square import logs
from square.core.context import GuildContext
from square.core.view import DesignerView, button, dashboard_row, error_view, show_loading
from square.logs import memory, snipe_files
from square.logs.card import Upload, media
from square.utils.emoji import emoji
from square.utils.helpers import fmt_count

SNIPE_CHANNELS = [
    discord.ChannelType.text,
    discord.ChannelType.news,
    discord.ChannelType.voice,
    discord.ChannelType.stage_voice,
    discord.ChannelType.public_thread,
    discord.ChannelType.private_thread,
    discord.ChannelType.news_thread,
]


class SnipeView(DesignerView):
    def __init__(
        self,
        ctx: GuildContext,
        channel: discord.abc.GuildChannel | discord.Thread,
        found: list[memory.Snipe],
    ):
        super().__init__(ctx=ctx, check_author_interaction=True)
        self.channel, self.found, self.index = channel, found, 0

    async def _uploads(self, snipe: memory.Snipe) -> dict[int, Upload]:
        guild_id, files = self.channel.guild.id, snipe.message.files
        uploads: dict[int, Upload] = {}
        taken: set[str] = set()
        for index in snipe.kept:
            if (raw := await snipe_files.load(guild_id, self.channel.id, snipe.message.id, index)) is None:
                continue
            name = files[index].name.removeprefix("SPOILER_")
            # `attachment://` can't tell two files of the same name apart
            name = f"{index}_{name}" if name in taken else name
            taken.add(name)
            file = discord.File(io.BytesIO(raw), filename=name)
            uploads[index] = Upload(file, len(raw), files[index].spoiler, files[index].media)
        return uploads

    async def build(self) -> tuple[DesignerView, list[discord.File]]:
        snipe = self.found[self.index]
        saved = snipe.message
        uploads = await self._uploads(snipe)
        lost = [file.name for index, file in enumerate(saved.files) if index not in uploads]
        rows = [
            f"{emoji.owner} **Author**: <@{saved.author_id}> (`{saved.author_name}`)",
            f"{emoji.channel} **Channel**: {self.channel.mention}",
            f"{emoji.date} **Sent**: {logs.when(saved.sent_at)}",
            f"{emoji.duration} **Deleted**: {logs.when(snipe.at)}",
        ]
        if snipe.deleted_by:
            rows.append(f"{emoji.user} **Deleted By**: {snipe.deleted_by}")
        if saved.forwarded:
            rows.append(f"{emoji.forwarded} **Forwarded From**: {saved.forwarded}")
        if lost:
            rows.append(
                f"{emoji.img} **{'Not Saved' if uploads else 'Files'}**: {', '.join(f'`{name}`' for name in lost)}"
            )
        if saved.sticker and not saved.sticker.url:
            rows.append(f"{emoji.star} **Sticker**: `{saved.sticker.name}`")
        if saved.content:
            rows.append(f"{emoji.note} **Message**:\n{logs.clip(saved.content)}")

        self.clear_items()
        self.add_item(
            ui.Container(
                ui.Section(
                    ui.TextDisplay("## Deleted Message"),
                    ui.TextDisplay("\n".join(rows)),
                    accessory=ui.Thumbnail(saved.author_avatar),
                ),
                *media(
                    list(uploads.values()),
                    (discord.MediaGalleryItem(saved.sticker.url),) if saved.sticker and saved.sticker.url else (),
                ),
                ui.Separator(),
                ui.TextDisplay(f"-# Viewing {fmt_count(self.index + 1)} of {fmt_count(len(self.found))}"),
            )
        )
        last = len(self.found) - 1
        if last:
            self.add_item(
                ui.ActionRow(
                    button(
                        lambda interaction: self._go(interaction, last if self.index == 0 else self.index - 1),
                        emoji=emoji.previous_white,
                    ),
                    button(
                        lambda interaction: self._go(interaction, 0 if self.index == last else self.index + 1),
                        emoji=emoji.next_white,
                    ),
                )
            )
        return self, [upload.file for upload in uploads.values()]

    async def _go(self, interaction: discord.Interaction, index: int) -> None:
        if await show_loading(self, interaction):
            self.index = index
            view, files = await self.build()
            await interaction.edit_original_response(view=view, files=files, attachments=[])


class Snipe:
    @slash_command(name="snipe", contexts={discord.InteractionContextType.guild})
    @discord.default_permissions(manage_messages=True)
    @option("user", description="Only messages from this person.", required=False)
    @option(
        "channel",
        description="Another channel. Leave empty for this one.",
        required=False,
        channel_types=SNIPE_CHANNELS,
    )
    async def snipe(
        self,
        ctx: GuildContext,
        user: discord.User | None = None,
        channel: discord.abc.GuildChannel | discord.Thread | None = None,
    ):
        """Shows recently deleted messages."""
        guild = ctx.guild
        here = ctx.channel if isinstance(ctx.channel, discord.abc.GuildChannel | discord.Thread) else None
        channel = channel or here
        if channel is None:
            await ctx.respond(view=error_view("This channel can't be sniped."), ephemeral=True)
            return
        if not memory.active(guild.id):
            view = error_view("Snipe needs the **Messages** log on. Turn it on from the dashboard.")
            view.add_item(dashboard_row(guild.id, "/logs"))
            await ctx.respond(view=view, ephemeral=True)
            return
        if isinstance(ctx.author, discord.Member) and not channel.permissions_for(ctx.author).read_message_history:
            await ctx.respond(view=error_view(f"You can't read {channel.mention}."), ephemeral=True)
            return
        found = [
            snipe
            for snipe in memory.snipes(guild.id, channel.id)
            if (user is None or snipe.message.author_id == user.id)
            and not logs.ignored(guild, channel.id, guild.get_member(snipe.message.author_id), snipe.message.bot)
        ]
        if not found:
            who = f" from {user.mention} (`{user.name}`)" if user else ""
            await ctx.respond(
                view=error_view(f"No deleted messages{who} to snipe in {channel.mention}."), ephemeral=True
            )
            return
        if found[0].kept:
            await ctx.defer()
        view, files = await SnipeView(ctx, channel, found).build()
        await ctx.respond(view=view, files=files)
