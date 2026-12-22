import discord
import itertools
from discord.ext import commands
from src.bot.tools import bot_utils


class HelpPaginatorView(discord.ui.View):
    """Interactive pagination view for help pages with Previous/Next buttons."""

    def __init__(self, pages: list[str], author_id: int):
        super().__init__(timeout=None)
        self.pages = pages
        self.current_page = 0
        self.author_id = author_id
        self.message: discord.Message | None = None
        self._update_buttons()

    def format_page(self) -> str:
        page_header = f"**Page {self.current_page + 1}/{len(self.pages)}**\n"
        return page_header + self.pages[self.current_page]

    def _update_buttons(self):
        self.previous_button.disabled = self.current_page == 0
        self.page_indicator.label = f"{self.current_page + 1}/{len(self.pages)}"
        self.next_button.disabled = self.current_page == len(self.pages) - 1

    @discord.ui.button(label="\u25c0", style=discord.ButtonStyle.secondary)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message(
                "Only the command invoker can use these buttons.", ephemeral=True
            )
        self.current_page -= 1
        self._update_buttons()
        await interaction.response.edit_message(content=self.format_page(), view=self)

    @discord.ui.button(label="1/1", style=discord.ButtonStyle.secondary, disabled=True)
    async def page_indicator(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()

    @discord.ui.button(label="\u25b6", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message(
                "Only the command invoker can use these buttons.", ephemeral=True
            )
        self.current_page += 1
        self._update_buttons()
        await interaction.response.edit_message(content=self.format_page(), view=self)


class CustomHelpCommand(commands.DefaultHelpCommand):
    """Custom help command that sends DM notifications to the channel."""

    def __init__(self, **options):
        # Smaller page size so boxes are shorter with more pages
        options.setdefault("paginator", commands.Paginator(prefix="```", suffix="```", max_size=1000))
        super().__init__(**options)

    async def send_bot_help(self, mapping):
        """Override to add one page per top-level command after the overview page."""
        ctx = self.context
        bot = ctx.bot

        if bot.description:
            self.paginator.add_line(bot.description, empty=True)

        no_category = f"\u200b{self.no_category}:"

        def get_category(command, *, _no_category=no_category):
            cog = command.cog
            return f"{cog.qualified_name}:" if cog is not None else _no_category

        filtered = await self.filter_commands(bot.commands, sort=True, key=get_category)
        max_size = self.get_max_size(filtered)
        to_iterate = itertools.groupby(filtered, key=get_category)

        page_commands = []
        for category, cmds in to_iterate:
            cmds = sorted(cmds, key=lambda c: c.name) if self.sort_commands else list(cmds)
            self.add_indented_commands(cmds, heading=category, max_size=max_size)
            page_commands.extend(cmds)

        note = self.get_ending_note()
        if note:
            self.paginator.add_line()
            self.paginator.add_line(note)

        for cmd in page_commands:
            self.paginator.close_page()
            await self._add_command_page(cmd)

        await self.send_pages()

    async def _add_command_page(self, command: commands.Command) -> None:
        """Add the page of a top-level command, listing every subcommand of a group."""
        if not isinstance(command, commands.Group):
            self.add_command_formatting(command)
            return

        self.paginator.add_line(self.get_command_signature(command), empty=True)
        if command.short_doc:
            self.paginator.add_line(command.short_doc, empty=True)

        subcommands = await self._collect_subcommands(command)
        if not subcommands:
            return

        names = [sub.qualified_name.removeprefix(f"{command.qualified_name} ") for sub in subcommands]
        width = max(map(len, names))
        self.paginator.add_line("Subcommands:")
        for name, sub in zip(names, subcommands, strict=True):
            self.paginator.add_line(self.shorten_text(f"  {name:<{width}} {sub.short_doc}"))

    async def _collect_subcommands(self, group: commands.Group) -> list[commands.Command]:
        """Return the visible subcommands of a group, including nested ones."""
        collected = []
        for sub in await self.filter_commands(group.commands, sort=self.sort_commands):
            collected.append(sub)
            if isinstance(sub, commands.Group):
                collected.extend(await self._collect_subcommands(sub))
        return collected

    async def send_pages(self):
        """Override send_pages to send as paginated regular messages."""
        destination = self.get_destination()

        if not self.paginator.pages:
            await destination.send("No help available")
            return

        if self.dm_help and not isinstance(destination, discord.DMChannel):
            # Send pages to DM with pagination
            await self._send_pages_to_dm()

            # Show notification in channel with profile picture
            notification_embed = discord.Embed(description="📬 Response sent to your DM", color=discord.Color.green())
            notification_embed.set_author(
                name=self.context.author.display_name,
                icon_url=(
                    self.context.author.avatar.url
                    if self.context.author.avatar
                    else self.context.author.default_avatar.url
                ),
            )
            await self.context.send(embed=bot_utils.inline_embed(notification_embed))
        else:
            # Send pages to channel or DM
            await self._send_pages_to_destination(destination)

    async def _send_pages_to_dm(self):
        """Send help pages to user's DM with button pagination."""
        pages = self.paginator.pages
        if len(pages) == 1:
            await self.context.author.send(pages[0])
        else:
            view = HelpPaginatorView(pages, self.context.author.id)
            msg = await self.context.author.send(content=view.format_page(), view=view)
            view.message = msg

    async def _send_pages_to_destination(self, destination):
        """Send help pages to specified destination with button pagination."""
        pages = self.paginator.pages
        if len(pages) == 1:
            await destination.send(pages[0])
        else:
            view = HelpPaginatorView(pages, self.context.author.id)
            msg = await destination.send(content=view.format_page(), view=view)
            view.message = msg
