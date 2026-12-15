import ast
import asyncio
import discord
import os
import re
import time
import traceback
from discord import ui
from discord.ext import commands
from functools import partial
from io import BytesIO, StringIO
from rich.pretty import pretty_repr
from square.core import Client
from square.core.cog import Cog
from square.core.view import DesignerView, button, error_view, modal, success_view
from square.utils import check, config
from square.utils.emoji import emoji
from square.utils.helpers import fmt_count, plural

FILENAME = "<eval>"
TASK_NAME = "square-eval"
QUICK = 1  # Seconds an eval gets to finish before a card with a Stop button shows up
TEXT_LIMIT = 3800  # A card's text can't go past 4000 characters

_FENCED = re.compile(r"(`{1,3})(?:\w*\n)?(.+?)\1", re.S)


def _unfence(text: str) -> str:
    match = _FENCED.fullmatch(text.strip())
    return match[2] if match else text


async def _execute(code: str, env: dict) -> object:
    """Runs the code as the body of a coroutine that returns its last expression."""
    body = ast.parse(code, FILENAME).body
    if body and isinstance(last := body[-1], ast.Expr):
        body[-1] = ast.copy_location(ast.Return(last.value), last)
    tree = ast.parse("async def main(): pass")
    if body:
        tree.body[0].body = body  # type: ignore
    exec(compile(tree, FILENAME, "exec"), env)
    return await env["main"]()


def _trace(error: BaseException) -> str:
    """The traceback from the evaluated code on, without the bot's own frames."""
    tb = error.__traceback__
    while tb and tb.tb_frame.f_code.co_filename != FILENAME:
        tb = tb.tb_next
    return "".join(traceback.format_exception(type(error), error, tb))


class Run:
    """One eval and its card, which is edited in place from running to done and on every rerun."""

    def __init__(self, client: Client, ctx: commands.Context, code: str):
        self.client = client
        self.ctx = ctx
        self.code = code
        self.card: discord.Message | None = None
        self.view: DesignerView | None = None

    async def start(self) -> None:
        output = StringIO()
        env = {
            "asyncio": asyncio,
            "commands": commands,
            "discord": discord,
            "os": os,
            "ui": ui,
            "client": self.client,
            "ctx": self.ctx,
            "author": self.ctx.author,
            "channel": self.ctx.channel,
            "guild": self.ctx.guild,
            "message": self.ctx.message,
            # Swapping `sys.stdout` would also catch what the rest of the bot prints meanwhile
            "print": partial(print, file=output),
        }
        started = time.perf_counter()
        task = asyncio.create_task(_execute(self.code, env), name=TASK_NAME)
        _, running = await asyncio.wait({task}, timeout=QUICK)
        if running:
            since = discord.utils.format_dt(discord.utils.utcnow(), "R")
            stop = button(partial(self._stop, task), label="Stop", emoji=emoji.stop_white)
            await self._show(f"{emoji.loading} Started {since}", stop, timeout=None)
            await asyncio.wait({task})
        took = time.perf_counter() - started
        length = f"`{took:,.1f}s`" if took >= 1 else f"`{took * 1000:.0f}ms`"

        color, shown = config.color.red, ""
        if task.cancelled():
            title = f"{emoji.stop_red} Stopped after {length}"
        elif error := task.exception():
            title = f"{emoji.error} Failed after {length}"
            shown = _trace(error)
        else:
            title = f"{emoji.success} Finished in {length}"
            color = config.color.green
            if (result := task.result()) is not None:
                shown = result if isinstance(result, str) else pretty_repr(result)
        await self._show(
            title,
            button(self._edit, label="Edit", emoji=emoji.console_white),
            button(self._delete, label="Delete", emoji=emoji.bin_white),
            text="\n".join(part for part in (output.getvalue().rstrip(), shown.rstrip()) if part),
            color=color,
        )

    async def _show(
        self,
        title: str,
        *buttons: ui.Button,
        text: str = "",
        color: int | None = None,
        timeout: float | None = 180,
    ) -> None:
        card = ui.Container(ui.TextDisplay(title), color=color)
        block = text.replace("```", "`​``")
        attached = len(block) > TEXT_LIMIT
        if attached:
            card.add_item(ui.File("attachment://output.txt"))
        elif block:
            card.add_item(ui.TextDisplay(f"```py\n{block}\n```"))
        view = DesignerView(card, ui.ActionRow(*buttons), ctx=self.ctx, check_author_interaction=True, timeout=timeout)

        def files() -> list[discord.File]:
            return [discord.File(BytesIO(text.encode()), "output.txt")] if attached else []

        if self.view:
            self.view.stop()
        self.view = view
        if self.card:
            try:
                await self.card.edit(view=view, attachments=[], files=files())
                return
            except discord.NotFound:
                # The code may have purged its own card, the result still has to land somewhere
                pass
        reference = self.ctx.message.to_reference(fail_if_not_exists=False)
        self.card = await self.ctx.send(view=view, files=files(), reference=reference, mention_author=False)

    async def _stop(self, task: asyncio.Task, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        task.cancel()

    async def _edit(self, interaction: discord.Interaction) -> None:
        field = ui.InputText(style=discord.InputTextStyle.long, value=self.code, max_length=4000)

        async def submit(interaction: discord.Interaction) -> None:
            await interaction.response.defer()
            self.code = _unfence(field.value or "")
            await self.start()

        await interaction.response.send_modal(modal("Edit and rerun", ui.Label("Code", field), on_submit=submit))

    async def _delete(self, interaction: discord.Interaction) -> None:
        if self.view:
            self.view.stop()
        await interaction.response.defer()
        await interaction.delete_original_response()


class Eval(Cog):
    def __init__(self, client: Client):
        self.client = client

    @commands.command(name="eval", hidden=True)
    @check.is_owner()
    async def _eval(self, ctx: commands.Context, *, code: str = ""):
        """Runs Python code, or stops every running eval with `eval stop`."""
        if not code:
            return
        if code != "stop":
            await Run(self.client, ctx, _unfence(code)).start()
            return
        # Looked up by name, so evals started before a cog reload are found too
        tasks = [task for task in asyncio.all_tasks() if task.get_name() == TASK_NAME]
        for task in tasks:
            task.cancel()
        count = len(tasks)
        stopped = success_view(f"Stopped `{fmt_count(count)}` running {plural(count, 'eval')}.")
        await ctx.reply(view=stopped if tasks else error_view("No evals are running."), mention_author=False)
