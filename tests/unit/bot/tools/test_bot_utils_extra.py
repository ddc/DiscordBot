"""Additional tests for bot_utils module to cover uncovered lines."""

import discord
import pytest
import sys
from unittest.mock import AsyncMock, MagicMock, Mock, patch

sys.modules["ddcDatabases"] = Mock()

from src.bot.tools import bot_utils
from src.bot.tools.bot_utils import EmbedPaginatorView
lazy from src.bot.constants import messages


class TestSendHelpMsg:
    """Test send_help_msg function (lines 112-116)."""

    @pytest.fixture
    def mock_ctx(self):
        """Create a mock context for send_help_msg."""
        ctx = MagicMock()
        ctx.bot = MagicMock()
        ctx.bot.help_command = MagicMock()
        ctx.author = MagicMock()
        ctx.author.send = AsyncMock()
        ctx.send = AsyncMock()
        return ctx

    @pytest.fixture
    def mock_cmd(self):
        """Create a mock command with help text."""
        cmd = MagicMock()
        cmd.help = "This is the help text for the command."
        return cmd

    @pytest.mark.asyncio
    async def test_send_help_msg_dm_help_true(self, mock_ctx, mock_cmd):
        """Test send_help_msg sends to author DM when dm_help is True."""
        mock_ctx.bot.help_command.dm_help = True

        await bot_utils.send_help_msg(mock_ctx, mock_cmd)

        mock_ctx.author.send.assert_called_once_with("```This is the help text for the command.```")
        mock_ctx.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_help_msg_dm_help_false(self, mock_ctx, mock_cmd):
        """Test send_help_msg sends to channel when dm_help is False."""
        mock_ctx.bot.help_command.dm_help = False

        await bot_utils.send_help_msg(mock_ctx, mock_cmd)

        mock_ctx.send.assert_called_once_with("```This is the help text for the command.```")
        mock_ctx.author.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_help_msg_formats_with_box(self, mock_ctx, mock_cmd):
        """Test that send_help_msg wraps help text in code block formatting."""
        mock_ctx.bot.help_command.dm_help = False
        mock_cmd.help = "usage: !command <arg>"

        await bot_utils.send_help_msg(mock_ctx, mock_cmd)

        mock_ctx.send.assert_called_once_with("```usage: !command <arg>```")


class TestSendEmbed:
    """Test send_embed function (lines 119-144)."""

    @pytest.fixture
    def mock_ctx(self):
        """Create a mock context for send_embed."""
        ctx = MagicMock()
        ctx.bot = MagicMock()
        ctx.bot.settings = {"bot": {"EmbedColor": discord.Color.blue()}}
        ctx.bot.logger = MagicMock()
        ctx.message = MagicMock()
        ctx.message.author = MagicMock()
        ctx.message.author.display_name = "TestUser"
        ctx.message.author.avatar = MagicMock()
        ctx.message.author.avatar.url = "https://example.com/avatar.png"
        ctx.message.author.display_avatar = MagicMock()
        ctx.message.author.display_avatar.url = "https://example.com/avatar.png"
        ctx.author = MagicMock()
        ctx.author.send = AsyncMock()
        ctx.author.display_name = "TestUser"
        ctx.author.avatar = MagicMock()
        ctx.author.avatar.url = "https://example.com/avatar.png"
        ctx.author.default_avatar = MagicMock()
        ctx.author.default_avatar.url = "https://example.com/default.png"
        ctx.send = AsyncMock()
        ctx.channel = MagicMock()
        return ctx

    @pytest.mark.asyncio
    async def test_send_embed_no_color_sets_from_settings(self, mock_ctx):
        """Test that embed with no color gets color from bot settings."""
        embed = discord.Embed(description="Test")
        assert embed.color is None

        await bot_utils.send_embed(mock_ctx, embed)

        assert embed.color == discord.Color.blue()

    @pytest.mark.asyncio
    async def test_send_embed_with_color_keeps_color(self, mock_ctx):
        """Test that embed with existing color keeps its color."""
        embed = discord.Embed(description="Test", color=discord.Color.red())

        await bot_utils.send_embed(mock_ctx, embed)

        assert embed.color == discord.Color.red()

    @pytest.mark.asyncio
    async def test_send_embed_no_author_sets_from_ctx(self, mock_ctx):
        """Test that embed with no author gets author from context."""
        embed = discord.Embed(description="Test", color=discord.Color.green())

        await bot_utils.send_embed(mock_ctx, embed)

        assert embed.author.name == "TestUser"
        assert embed.author.icon_url == "https://example.com/avatar.png"

    @pytest.mark.asyncio
    async def test_send_embed_with_author_keeps_author(self, mock_ctx):
        """Test that embed with existing author keeps its author."""
        embed = discord.Embed(description="Test", color=discord.Color.green())
        embed.set_author(name="ExistingAuthor", icon_url="https://other.com/pic.png")

        await bot_utils.send_embed(mock_ctx, embed)

        assert embed.author.name == "ExistingAuthor"

    @pytest.mark.asyncio
    async def test_send_embed_private_message(self, mock_ctx):
        """Test send_embed when in a private/DM channel."""
        mock_ctx.channel = MagicMock(spec=discord.DMChannel)
        embed = discord.Embed(description="DM content", color=discord.Color.green())

        await bot_utils.send_embed(mock_ctx, embed)

        mock_ctx.author.send.assert_called_once_with(embed=embed)
        mock_ctx.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_embed_dm_true(self, mock_ctx):
        """Test send_embed with dm=True sends to DM and notification to channel."""
        embed = discord.Embed(description="DM content", color=discord.Color.green())

        await bot_utils.send_embed(mock_ctx, embed, dm=True)

        mock_ctx.author.send.assert_called_once_with(embed=embed)

        mock_ctx.send.assert_called_once()
        notification_call = mock_ctx.send.call_args
        notification_embed = notification_call[1]["embed"]
        assert isinstance(notification_embed, discord.Embed)
        assert notification_embed.color == discord.Color.green()
        assert "Response sent to your DM" in notification_embed.description

    @pytest.mark.asyncio
    async def test_send_embed_dm_true_notification_author_with_avatar(self, mock_ctx):
        """Test DM notification embed uses author avatar."""
        embed = discord.Embed(description="Test", color=discord.Color.green())

        await bot_utils.send_embed(mock_ctx, embed, dm=True)

        notification_call = mock_ctx.send.call_args
        notification_embed = notification_call[1]["embed"]
        assert notification_embed.author.name == "TestUser"
        assert notification_embed.author.icon_url == "https://example.com/avatar.png"

    @pytest.mark.asyncio
    async def test_send_embed_dm_true_notification_author_no_avatar(self, mock_ctx):
        """Test DM notification embed uses default avatar when no avatar set."""
        mock_ctx.author.avatar = None
        embed = discord.Embed(description="Test", color=discord.Color.green())

        await bot_utils.send_embed(mock_ctx, embed, dm=True)

        notification_call = mock_ctx.send.call_args
        notification_embed = notification_call[1]["embed"]
        assert notification_embed.author.icon_url == "https://example.com/default.png"

    @pytest.mark.asyncio
    async def test_send_embed_normal_channel_send(self, mock_ctx):
        """Test send_embed sends to channel when not DM and dm=False."""
        embed = discord.Embed(description="Channel content", color=discord.Color.green())

        await bot_utils.send_embed(mock_ctx, embed, dm=False)

        mock_ctx.send.assert_called_once_with(embed=embed)
        mock_ctx.author.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_embed_discord_forbidden_dm_shows_disabled_msg(self, mock_ctx):
        """Test send_embed shows DM disabled message when DM send fails."""
        embed = discord.Embed(description="Test", color=discord.Color.green())
        mock_ctx.channel = MagicMock(spec=discord.DMChannel)
        mock_ctx.author.send.side_effect = discord.Forbidden(MagicMock(), "Cannot send messages")

        await bot_utils.send_embed(mock_ctx, embed)

        mock_ctx.bot.log.error.assert_called_once()
        mock_ctx.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_embed_discord_http_exception_channel_logs_error(self, mock_ctx):
        """Test send_embed logs error when channel send fails (no DM disabled message)."""
        embed = discord.Embed(description="Test", color=discord.Color.green())
        mock_ctx.send.side_effect = discord.HTTPException(MagicMock(), "HTTP error")

        await bot_utils.send_embed(mock_ctx, embed, dm=False)

        mock_ctx.bot.log.error.assert_called_once()
        assert "Failed to send message" in mock_ctx.bot.log.error.call_args[0][0]

    @pytest.mark.asyncio
    async def test_send_embed_generic_exception(self, mock_ctx):
        """Test send_embed handles generic Exception."""
        embed = discord.Embed(description="Test", color=discord.Color.green())
        mock_ctx.send.side_effect = ValueError("Some unexpected error")

        await bot_utils.send_embed(mock_ctx, embed, dm=False)

        mock_ctx.bot.log.error.assert_called_once()
        assert "Unexpected error" in mock_ctx.bot.log.error.call_args[0][0]


class TestDeleteMessage:
    """Test delete_message function - specifically the warning=True path (lines 159-160)."""

    @pytest.fixture
    def mock_ctx(self):
        """Create a mock context for delete_message."""
        ctx = MagicMock()
        ctx.message = MagicMock()
        ctx.message.delete = AsyncMock()
        ctx.channel = MagicMock()
        ctx.bot = MagicMock()
        ctx.bot.settings = {"bot": {"EmbedColor": discord.Color.blue()}}
        ctx.bot.log = MagicMock()
        ctx.send = AsyncMock()
        ctx.message.author = MagicMock()
        ctx.message.author.display_name = "TestUser"
        ctx.message.author.avatar = MagicMock()
        ctx.message.author.avatar.url = "https://example.com/avatar.png"
        return ctx

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.send_msg")
    async def test_delete_message_warning_true_success(self, mock_send_msg, mock_ctx):
        """Test delete_message with warning=True sends privacy message after successful delete."""
        await bot_utils.delete_message(mock_ctx, warning=True)

        mock_ctx.message.delete.assert_called_once()
        mock_send_msg.assert_called_once()
        call_args = mock_send_msg.call_args[0]
        assert call_args[0] == mock_ctx

        assert call_args[1] == messages.BotUtils.MESSAGE_REMOVED_FOR_PRIVACY
        assert call_args[2] is False
        assert call_args[3] is None

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.send_msg")
    async def test_delete_message_warning_true_delete_fails(self, mock_send_msg, mock_ctx):
        """Test delete_message with warning=True sends error message when delete fails."""
        mock_ctx.message.delete.side_effect = discord.Forbidden(MagicMock(), "No permission")

        await bot_utils.delete_message(mock_ctx, warning=True)

        mock_send_msg.assert_called_once()
        call_args = mock_send_msg.call_args[0]
        assert call_args[0] == mock_ctx

        assert call_args[1] == messages.BotUtils.DELETE_MESSAGE_NO_PERMISSION
        assert call_args[2] is False
        assert call_args[3] == discord.Color.red()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.send_msg")
    async def test_delete_message_warning_false_success(self, mock_send_msg, mock_ctx):
        """Test delete_message with warning=False does not send message after successful delete."""
        await bot_utils.delete_message(mock_ctx, warning=False)

        mock_ctx.message.delete.assert_called_once()
        mock_send_msg.assert_not_called()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.send_msg")
    async def test_delete_message_warning_false_delete_fails(self, mock_send_msg, mock_ctx):
        """Test delete_message with warning=False does not send message even when delete fails."""
        mock_ctx.message.delete.side_effect = Exception("Delete failed")

        await bot_utils.delete_message(mock_ctx, warning=False)

        mock_send_msg.assert_not_called()
        mock_ctx.bot.log.error.assert_called_once()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.send_msg")
    async def test_delete_message_private_message_no_action(self, mock_send_msg):
        """Test delete_message does nothing for private messages."""
        ctx = MagicMock()
        ctx.channel = MagicMock(spec=discord.DMChannel)
        ctx.message = MagicMock()
        ctx.message.delete = AsyncMock()

        await bot_utils.delete_message(ctx, warning=True)

        ctx.message.delete.assert_not_called()
        mock_send_msg.assert_not_called()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.send_msg")
    async def test_delete_message_warning_true_logs_error_on_failure(self, mock_send_msg, mock_ctx):
        """Test delete_message logs error when delete fails."""
        mock_ctx.message.delete.side_effect = Exception("Permission denied")

        await bot_utils.delete_message(mock_ctx, warning=True)

        mock_ctx.bot.log.error.assert_called_once()
        error_msg = mock_ctx.bot.log.error.call_args[0][0]
        assert "Permission denied" in error_msg


class TestGetServerSystemChannel:
    """Test get_server_system_channel function (lines 241-255)."""

    def test_returns_system_channel_if_exists(self):
        """Test that system_channel is returned when set."""
        server = MagicMock()
        system_channel = MagicMock(spec=discord.TextChannel)
        server.system_channel = system_channel

        result = bot_utils.get_server_system_channel(server)

        assert result is system_channel

    def test_no_system_channel_finds_readable_channel(self):
        """Test that first readable text channel is returned when no system_channel."""
        server = MagicMock()
        server.system_channel = None

        channel1 = MagicMock()
        channel1.position = 0

        everyone_role = MagicMock()
        everyone_role.name = "@everyone"

        permissions = MagicMock()
        permissions.read_messages = True

        channel1.overwrites = {everyone_role: permissions}

        server.text_channels = [channel1]

        result = bot_utils.get_server_system_channel(server)

        assert result is channel1

    def test_no_system_channel_permissions_none_is_readable(self):
        """Test that read_messages=None is treated as readable."""
        server = MagicMock()
        server.system_channel = None

        channel = MagicMock()
        channel.position = 0

        everyone_role = MagicMock()
        everyone_role.name = "@everyone"

        permissions = MagicMock()
        permissions.read_messages = None

        channel.overwrites = {everyone_role: permissions}

        server.text_channels = [channel]

        result = bot_utils.get_server_system_channel(server)

        assert result is channel

    def test_no_system_channel_read_messages_false_not_returned(self):
        """Test that channel with read_messages=False is not returned."""
        server = MagicMock()
        server.system_channel = None

        channel = MagicMock()
        channel.position = 0

        everyone_role = MagicMock()
        everyone_role.name = "@everyone"

        permissions = MagicMock()
        permissions.read_messages = False

        channel.overwrites = {everyone_role: permissions}

        server.text_channels = [channel]

        result = bot_utils.get_server_system_channel(server)

        assert result is None

    def test_no_system_channel_no_overwrites_attribute(self):
        """Test that channels without overwrites attribute are skipped."""
        server = MagicMock()
        server.system_channel = None

        channel = MagicMock()
        channel.position = 0
        del channel.overwrites

        server.text_channels = [channel]

        result = bot_utils.get_server_system_channel(server)

        assert result is None

    def test_no_system_channel_returns_first_by_position(self):
        """Test that channels are sorted by position and first readable is returned."""
        server = MagicMock()
        server.system_channel = None

        everyone_role = MagicMock()
        everyone_role.name = "@everyone"

        channel_high = MagicMock()
        channel_high.position = 2
        permissions_high = MagicMock()
        permissions_high.read_messages = True
        channel_high.overwrites = {everyone_role: permissions_high}

        channel_low = MagicMock()
        channel_low.position = 0
        permissions_low = MagicMock()
        permissions_low.read_messages = True
        channel_low.overwrites = {everyone_role: permissions_low}

        server.text_channels = [channel_high, channel_low]

        result = bot_utils.get_server_system_channel(server)

        assert result is channel_low

    def test_no_system_channel_no_text_channels(self):
        """Test returns None when no text channels exist."""
        server = MagicMock()
        server.system_channel = None
        server.text_channels = []

        result = bot_utils.get_server_system_channel(server)

        assert result is None

    def test_no_system_channel_target_without_name_attribute(self):
        """Test that overwrites targets without name attribute are skipped."""
        server = MagicMock()
        server.system_channel = None

        channel = MagicMock()
        channel.position = 0

        target_no_name = MagicMock()
        del target_no_name.name

        permissions = MagicMock()
        permissions.read_messages = True

        channel.overwrites = {target_no_name: permissions}

        server.text_channels = [channel]

        result = bot_utils.get_server_system_channel(server)

        assert result is None

    def test_no_system_channel_target_name_not_everyone(self):
        """Test that targets with name other than @everyone are skipped."""
        server = MagicMock()
        server.system_channel = None

        channel = MagicMock()
        channel.position = 0

        admin_role = MagicMock()
        admin_role.name = "Admin"

        permissions = MagicMock()
        permissions.read_messages = True

        channel.overwrites = {admin_role: permissions}

        server.text_channels = [channel]

        result = bot_utils.get_server_system_channel(server)

        assert result is None

    def test_no_system_channel_multiple_overwrites_with_everyone(self):
        """Test channel with multiple overwrites including @everyone."""
        server = MagicMock()
        server.system_channel = None

        channel = MagicMock()
        channel.position = 0

        admin_role = MagicMock()
        admin_role.name = "Admin"
        admin_permissions = MagicMock()
        admin_permissions.read_messages = True

        everyone_role = MagicMock()
        everyone_role.name = "@everyone"
        everyone_permissions = MagicMock()
        everyone_permissions.read_messages = True

        channel.overwrites = {admin_role: admin_permissions, everyone_role: everyone_permissions}

        server.text_channels = [channel]

        result = bot_utils.get_server_system_channel(server)

        assert result is channel

    def test_no_system_channel_skips_unreadable_finds_readable(self):
        """Test skips channel with denied read and finds readable one."""
        server = MagicMock()
        server.system_channel = None

        everyone_role = MagicMock()
        everyone_role.name = "@everyone"

        channel1 = MagicMock()
        channel1.position = 0
        perms1 = MagicMock()
        perms1.read_messages = False
        channel1.overwrites = {everyone_role: perms1}

        channel2 = MagicMock()
        channel2.position = 1
        perms2 = MagicMock()
        perms2.read_messages = True
        channel2.overwrites = {everyone_role: perms2}

        server.text_channels = [channel1, channel2]

        result = bot_utils.get_server_system_channel(server)

        assert result is channel2


class TestSendEmbedDmFallback:
    """Test send_embed DM fallback paths (lines 140-142, 155-156)."""

    @pytest.fixture
    def mock_ctx(self):
        ctx = MagicMock()
        ctx.bot = MagicMock()
        ctx.bot.settings = {"bot": {"EmbedColor": discord.Color.blue()}}
        ctx.message = MagicMock()
        ctx.message.author.display_name = "TestUser"
        ctx.message.author.display_avatar.url = "https://example.com/avatar.png"
        ctx.author = MagicMock()
        ctx.author.send = AsyncMock()
        ctx.author.display_name = "TestUser"
        ctx.author.avatar = MagicMock()
        ctx.author.avatar.url = "https://example.com/avatar.png"
        ctx.send = AsyncMock()
        ctx.channel = MagicMock()
        return ctx

    @pytest.mark.asyncio
    async def test_dm_send_fails_falls_back_to_channel(self, mock_ctx):
        """Test that when DM send fails, embed is sent to channel instead (lines 140-142)."""
        embed = discord.Embed(description="Test", color=discord.Color.green())
        mock_ctx.author.send.side_effect = discord.Forbidden(MagicMock(), "Cannot send DM")

        await bot_utils.send_embed(mock_ctx, embed, dm=True)

        mock_ctx.send.assert_called_once_with(embed=embed)

    @pytest.mark.asyncio
    async def test_dm_disabled_fallback_also_fails(self, mock_ctx):
        """Test that when DM disabled message itself fails to send (lines 155-156)."""
        embed = discord.Embed(description="Test", color=discord.Color.green())
        mock_ctx.channel = MagicMock(spec=discord.DMChannel)
        mock_ctx.author.send.side_effect = discord.Forbidden(MagicMock(), "Cannot send DM")
        mock_ctx.send.side_effect = discord.Forbidden(MagicMock(), "Cannot send to channel either")

        await bot_utils.send_embed(mock_ctx, embed)

        mock_ctx.bot.log.error.assert_called_once()


class TestEmbedPaginatorView:
    """Test EmbedPaginatorView class (lines 174-208)."""

    def _make_pages(self, count=3):
        return [discord.Embed(title=f"Page {i + 1}") for i in range(count)]

    @pytest.mark.asyncio
    async def test_init(self):
        """Test EmbedPaginatorView initialization (lines 174-179)."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=123)

        assert view.pages is pages
        assert view.current_page == 0
        assert view.author_id == 123
        assert view.message is None
        assert view.timeout is None

    @pytest.mark.asyncio
    async def test_update_buttons_first_page(self):
        """Test _update_buttons on first page (lines 182-184)."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=1)

        assert view.previous_button.disabled is True
        assert view.next_button.disabled is False
        assert view.page_indicator.label == "1/3"

    @pytest.mark.asyncio
    async def test_update_buttons_middle_page(self):
        """Test _update_buttons on middle page."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=1)
        view.current_page = 1
        view._update_buttons()

        assert view.previous_button.disabled is False
        assert view.next_button.disabled is False
        assert view.page_indicator.label == "2/3"

    @pytest.mark.asyncio
    async def test_update_buttons_last_page(self):
        """Test _update_buttons on last page."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=1)
        view.current_page = 2
        view._update_buttons()

        assert view.previous_button.disabled is False
        assert view.next_button.disabled is True
        assert view.page_indicator.label == "3/3"

    @pytest.mark.asyncio
    async def test_next_button_callback(self):
        """Test next_button advances page (lines 202-208)."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=42)
        interaction = MagicMock()
        interaction.user.id = 42
        interaction.response = AsyncMock()

        with patch.object(view, "_save_current_page", new_callable=AsyncMock):
            await view.next_button.callback(interaction)

        assert view.current_page == 1
        interaction.response.edit_message.assert_called_once_with(embed=pages[1], view=view)

    @pytest.mark.asyncio
    async def test_previous_button_callback(self):
        """Test previous_button goes back (lines 188-194)."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=42)
        view.current_page = 2
        view._update_buttons()
        interaction = MagicMock()
        interaction.user.id = 42
        interaction.response = AsyncMock()

        with patch.object(view, "_save_current_page", new_callable=AsyncMock):
            await view.previous_button.callback(interaction)

        assert view.current_page == 1
        interaction.response.edit_message.assert_called_once_with(embed=pages[1], view=view)

    @pytest.mark.asyncio
    async def test_next_button_allows_any_user(self):
        """Test next_button lets any user (not just the invoker) advance the page."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=42)
        interaction = MagicMock()
        interaction.user.id = 999
        interaction.response = AsyncMock()

        with patch.object(view, "_save_current_page", new_callable=AsyncMock):
            await view.next_button.callback(interaction)

        assert view.current_page == 1
        interaction.response.edit_message.assert_called_once()
        interaction.response.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_previous_button_allows_any_user(self):
        """Test previous_button lets any user (not just the invoker) go back."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=42)
        view.current_page = 1
        interaction = MagicMock()
        interaction.user.id = 999
        interaction.response = AsyncMock()

        with patch.object(view, "_save_current_page", new_callable=AsyncMock):
            await view.previous_button.callback(interaction)

        assert view.current_page == 0
        interaction.response.edit_message.assert_called_once()
        interaction.response.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_page_indicator_defers(self):
        """Test page_indicator just defers (line 198)."""
        pages = self._make_pages()
        view = EmbedPaginatorView(pages, author_id=1)
        interaction = MagicMock()
        interaction.response = AsyncMock()

        await view.page_indicator.callback(interaction)

        interaction.response.defer.assert_called_once()


class TestSendPaginatedEmbed:
    """Test send_paginated_embed function (lines 217-246)."""

    @pytest.fixture
    def mock_ctx(self):
        ctx = MagicMock()
        ctx.bot = MagicMock()
        ctx.bot.settings = {"bot": {"EmbedColor": discord.Color.blue()}}
        ctx.message = MagicMock()
        ctx.message.author.id = 12345
        ctx.message.author.display_name = "TestUser"
        ctx.message.author.display_avatar.url = "https://example.com/avatar.png"
        ctx.send = AsyncMock()
        ctx.channel = MagicMock()
        return ctx

    @pytest.mark.asyncio
    async def test_no_pagination_under_limit(self, mock_ctx):
        """Test embed with <=25 fields is sent directly via send_embed (line 217-219)."""
        embed = discord.Embed(color=discord.Color.green())
        embed.set_author(name="Author", icon_url="https://example.com/pic.png")
        for i in range(5):
            embed.add_field(name=f"Field {i}", value=f"Value {i}")

        with patch("src.bot.tools.bot_utils.send_embed") as mock_send:
            await bot_utils.send_paginated_embed(mock_ctx, embed)
            mock_send.assert_called_once_with(mock_ctx, embed)

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_pagination_splits_fields(self, mock_dal_class, mock_ctx):
        """Test embed with >25 fields is split into pages (lines 221-246)."""
        mock_dal = MagicMock()
        mock_dal.insert_embed_pages = AsyncMock()
        mock_dal_class.return_value = mock_dal

        embed = discord.Embed(color=discord.Color.green(), description="Test desc")
        embed.set_author(name="Author", icon_url="https://example.com/pic.png")
        embed.set_thumbnail(url="https://example.com/thumb.png")
        for i in range(30):
            embed.add_field(name=f"Field {i}", value=f"Value {i}")

        await bot_utils.send_paginated_embed(mock_ctx, embed)

        mock_ctx.send.assert_called_once()
        call_kwargs = mock_ctx.send.call_args[1]
        sent_embed = call_kwargs["embed"]
        assert len(sent_embed.fields) == 25
        assert isinstance(call_kwargs["view"], EmbedPaginatorView)

        view = call_kwargs["view"]
        assert len(view.pages) == 2
        assert len(view.pages[0].fields) == 25
        assert len(view.pages[1].fields) == 5
        assert view.pages[0].description == "`Test desc`"
        assert view.pages[0].author.name == "Author"
        assert view.pages[0].thumbnail.url == "https://example.com/thumb.png"
        assert "Page 1/2" in view.pages[0].footer.text

    @pytest.mark.asyncio
    async def test_pagination_exactly_25_no_split(self, mock_ctx):
        """Test embed with exactly 25 fields is sent directly."""
        embed = discord.Embed(color=discord.Color.green())
        for i in range(25):
            embed.add_field(name=f"Field {i}", value=f"Value {i}")

        with patch("src.bot.tools.bot_utils.send_embed") as mock_send:
            await bot_utils.send_paginated_embed(mock_ctx, embed)
            mock_send.assert_called_once()

    @pytest.mark.asyncio
    async def test_pagination_single_page_after_split(self, mock_ctx):
        """Test that if split results in 1 page, send_embed is used (line 240-242)."""
        embed = discord.Embed(color=discord.Color.green())
        for i in range(26):
            embed.add_field(name=f"Field {i}", value=f"Value {i}")

        with patch("src.bot.tools.bot_utils.send_embed") as mock_send:
            await bot_utils.send_paginated_embed(mock_ctx, embed, max_fields=30)
            mock_send.assert_called_once()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_pagination_no_color_uses_settings(self, mock_dal_class, mock_ctx):
        """Test that embed without color gets it from settings."""
        mock_dal = MagicMock()
        mock_dal.insert_embed_pages = AsyncMock()
        mock_dal_class.return_value = mock_dal

        embed = discord.Embed()
        for i in range(30):
            embed.add_field(name=f"Field {i}", value=f"Value {i}")

        await bot_utils.send_paginated_embed(mock_ctx, embed)

        call_kwargs = mock_ctx.send.call_args[1]
        view = call_kwargs["view"]
        assert view.pages[0].color == discord.Color.blue()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_pagination_stores_message(self, mock_dal_class, mock_ctx):
        """Test that view.message is set after sending."""
        mock_dal = MagicMock()
        mock_dal.insert_embed_pages = AsyncMock()
        mock_dal_class.return_value = mock_dal

        embed = discord.Embed(color=discord.Color.green())
        for i in range(30):
            embed.add_field(name=f"Field {i}", value=f"Value {i}")

        sent_msg = MagicMock()
        mock_ctx.send.return_value = sent_msg

        await bot_utils.send_paginated_embed(mock_ctx, embed)

        call_kwargs = mock_ctx.send.call_args[1]
        view = call_kwargs["view"]
        assert view.message is sent_msg


class TestEmbedPaginatorViewPersistence:
    """Test EmbedPaginatorView database persistence methods."""

    def _make_pages(self, count=3):
        return [discord.Embed(title=f"Page {i + 1}", description=f"Content {i + 1}") for i in range(count)]

    def test_embed_to_dict(self):
        """Test _embed_to_dict converts embed to dict."""
        embed = discord.Embed(title="Test", description="Desc", color=discord.Color.green())
        result = EmbedPaginatorView._embed_to_dict(embed)
        assert isinstance(result, dict)
        assert result["title"] == "Test"
        assert result["description"] == "Desc"

    def test_dict_to_embed(self):
        """Test _dict_to_embed converts dict back to embed."""
        data = {"title": "Test", "description": "Desc", "color": 0x00FF00}
        result = EmbedPaginatorView._dict_to_embed(data)
        assert isinstance(result, discord.Embed)
        assert result.title == "Test"
        assert result.description == "Desc"

    def test_embed_roundtrip(self):
        """Test embed -> dict -> embed preserves data."""
        original = discord.Embed(title="Round", description="Trip", color=discord.Color.red())
        original.set_footer(text="Footer")
        data = EmbedPaginatorView._embed_to_dict(original)
        restored = EmbedPaginatorView._dict_to_embed(data)
        assert restored.title == original.title
        assert restored.description == original.description
        assert restored.footer.text == original.footer.text

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_send_and_save(self, mock_dal_class):
        """Test send_and_save sends message and saves to DB."""
        mock_dal = MagicMock()
        mock_dal.insert_embed_pages = AsyncMock()
        mock_dal_class.return_value = mock_dal

        pages = self._make_pages(2)
        view = EmbedPaginatorView(pages, author_id=42)

        ctx = MagicMock()
        mock_msg = MagicMock()
        mock_msg.id = 111
        mock_msg.channel.id = 222
        ctx.send = AsyncMock(return_value=mock_msg)
        ctx.bot.db_session = MagicMock()
        ctx.bot.log = MagicMock()

        await view.send_and_save(ctx)

        assert view.message is mock_msg
        ctx.send.assert_called_once()
        mock_dal.insert_embed_pages.assert_awaited_once()
        call_args = mock_dal.insert_embed_pages.call_args
        assert call_args[0][0] == 111
        assert call_args[0][1] == 222
        assert call_args[0][2] == 42
        assert len(call_args[0][3]) == 2

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_send_and_save_retries_on_transient_error(self, mock_dal_class):
        """send_and_save retries on 429 code 40062 instead of letting it propagate."""
        mock_dal = MagicMock()
        mock_dal.insert_embed_pages = AsyncMock()
        mock_dal_class.return_value = mock_dal

        pages = self._make_pages(2)
        view = EmbedPaginatorView(pages, author_id=42)

        ctx = MagicMock()
        mock_msg = MagicMock()
        mock_msg.id = 111
        mock_msg.channel.id = 222
        rate_limited = _make_http_exception(429, code=40062)
        notice_msg = MagicMock()
        ctx.send = AsyncMock(side_effect=[rate_limited, notice_msg, mock_msg])
        ctx.bot.db_session = MagicMock()
        ctx.bot.log = MagicMock()

        with patch("src.bot.tools.bot_utils.asyncio.sleep", new_callable=AsyncMock):
            await view.send_and_save(ctx)

        assert ctx.send.await_count == 3
        assert view.message is mock_msg
        mock_dal.insert_embed_pages.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_load_from_db_pages_already_set(self, mock_dal_class):
        """Test _load_from_db returns True immediately when pages exist."""
        pages = self._make_pages(2)
        view = EmbedPaginatorView(pages, author_id=42)
        interaction = MagicMock()

        result = await view._load_from_db(interaction)

        assert result is True
        mock_dal_class.assert_not_called()

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_load_from_db_loads_from_database(self, mock_dal_class):
        """Test _load_from_db loads pages from DB when not in memory."""
        mock_dal = MagicMock()
        page_data = [{"title": "P1", "description": "D1"}, {"title": "P2", "description": "D2"}]
        mock_dal.get_embed_pages = AsyncMock(
            return_value={
                "pages": page_data,
                "current_page": 1,
                "author_id": 42,
            }
        )
        mock_dal_class.return_value = mock_dal

        view = EmbedPaginatorView()
        interaction = MagicMock()
        interaction.message.id = 111
        interaction.client.db_session = MagicMock()
        interaction.client.log = MagicMock()

        result = await view._load_from_db(interaction)

        assert result is True
        assert len(view.pages) == 2
        assert view.current_page == 1
        assert view.author_id == 42

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_load_from_db_record_not_found(self, mock_dal_class):
        """Test _load_from_db returns False when record not in DB."""
        mock_dal = MagicMock()
        mock_dal.get_embed_pages = AsyncMock(return_value=None)
        mock_dal_class.return_value = mock_dal

        view = EmbedPaginatorView()
        interaction = MagicMock()
        interaction.message.id = 999
        interaction.client.db_session = MagicMock()
        interaction.client.log = MagicMock()
        interaction.response = AsyncMock()

        result = await view._load_from_db(interaction)

        assert result is False
        interaction.response.send_message.assert_called_once_with("This pagination has expired.", ephemeral=True)

    @pytest.mark.asyncio
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_save_current_page(self, mock_dal_class):
        """Test _save_current_page updates DB."""
        mock_dal = MagicMock()
        mock_dal.update_current_page = AsyncMock()
        mock_dal_class.return_value = mock_dal

        pages = self._make_pages(3)
        view = EmbedPaginatorView(pages, author_id=42)
        view.current_page = 2

        interaction = MagicMock()
        interaction.message.id = 111
        interaction.client.db_session = MagicMock()
        interaction.client.log = MagicMock()

        await view._save_current_page(interaction)

        mock_dal.update_current_page.assert_awaited_once_with(111, 2)

    def test_init_no_pages(self):
        """Test EmbedPaginatorView with no pages defaults."""
        view = EmbedPaginatorView()
        assert view.pages == []
        assert view.author_id == 0
        assert view.page_indicator.label == "0/0"


class TestEmbedPagesDal:
    """Test EmbedPagesDal class."""

    @pytest.fixture
    def mock_dal(self):
        db_session = MagicMock()
        log = MagicMock()
        with patch("src.database.dal.bot.embed_pages_dal.DBUtilsAsync") as mock_db_utils_class:
            mock_db_utils = MagicMock()
            mock_db_utils.insert = AsyncMock()
            mock_db_utils.execute = AsyncMock()
            mock_db_utils.fetchall = AsyncMock(return_value=[])
            mock_db_utils_class.return_value = mock_db_utils
            from src.database.dal.bot.embed_pages_dal import EmbedPagesDal

            dal = EmbedPagesDal(db_session, log)
            dal._mock_db_utils = mock_db_utils
            return dal

    @pytest.mark.asyncio
    async def test_insert_embed_pages(self, mock_dal):
        """Test insert_embed_pages calls db_utils.insert."""
        pages = [{"title": "P1"}]
        await mock_dal.insert_embed_pages(111, 222, 42, pages)
        mock_dal._mock_db_utils.insert.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_get_embed_pages_found(self, mock_dal):
        """Test get_embed_pages returns record when found."""
        mock_dal._mock_db_utils.fetchall = AsyncMock(return_value=[{"message_id": 111, "pages": []}])
        result = await mock_dal.get_embed_pages(111)
        assert result == {"message_id": 111, "pages": []}

    @pytest.mark.asyncio
    async def test_get_embed_pages_not_found(self, mock_dal):
        """Test get_embed_pages returns None when not found."""
        mock_dal._mock_db_utils.fetchall = AsyncMock(return_value=[])
        result = await mock_dal.get_embed_pages(999)
        assert result is None

    @pytest.mark.asyncio
    async def test_update_current_page(self, mock_dal):
        """Test update_current_page calls db_utils.execute."""
        await mock_dal.update_current_page(111, 2)
        mock_dal._mock_db_utils.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_delete_embed_pages(self, mock_dal):
        """Test delete_embed_pages calls db_utils.execute."""
        await mock_dal.delete_embed_pages(111)
        mock_dal._mock_db_utils.execute.assert_awaited_once()


def _make_http_exception(status: int, code: int = 0) -> discord.HTTPException:
    """Build a discord.HTTPException with concrete status and Discord error code."""
    response = MagicMock()
    response.status = status
    return discord.HTTPException(response, {"message": "boom", "code": code})


class TestSendWithRetry:
    """Test send_with_retry helper for transient Discord errors."""

    @pytest.fixture
    def mock_ctx(self):
        ctx = MagicMock()
        ctx.bot = MagicMock()
        ctx.bot.log = MagicMock()
        ctx.send = AsyncMock()
        return ctx

    @pytest.mark.asyncio
    async def test_success_on_first_attempt_no_retry(self, mock_ctx):
        """Happy path: send_method called once, no notice sent."""
        send = AsyncMock(return_value="ok")
        result = await bot_utils.send_with_retry(mock_ctx, send, embed="x")
        assert result == "ok"
        send.assert_awaited_once_with(embed="x")
        mock_ctx.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_retries_on_500_then_succeeds(self, mock_ctx):
        """500 error → retry, second attempt succeeds; one channel notice sent."""
        send = AsyncMock(side_effect=[_make_http_exception(500), "ok"])
        with patch("src.bot.tools.bot_utils.asyncio.sleep", new_callable=AsyncMock):
            result = await bot_utils.send_with_retry(mock_ctx, send, embed="x")
        assert result == "ok"
        assert send.await_count == 2
        mock_ctx.send.assert_called_once()
        notice_embed = mock_ctx.send.call_args[1]["embed"]
        assert "retrying" in notice_embed.description.lower()

    @pytest.mark.asyncio
    async def test_retries_on_429_code_40062(self, mock_ctx):
        """429 with code 40062 is treated as transient and retried."""
        send = AsyncMock(side_effect=[_make_http_exception(429, code=40062), "ok"])
        with patch("src.bot.tools.bot_utils.asyncio.sleep", new_callable=AsyncMock):
            result = await bot_utils.send_with_retry(mock_ctx, send)
        assert result == "ok"
        assert send.await_count == 2

    @pytest.mark.asyncio
    async def test_does_not_retry_on_403_forbidden(self, mock_ctx):
        """Forbidden (403) is not transient — raises immediately."""
        forbidden = discord.Forbidden(MagicMock(status=403), {"message": "no", "code": 50007})
        send = AsyncMock(side_effect=forbidden)
        with pytest.raises(discord.Forbidden):
            await bot_utils.send_with_retry(mock_ctx, send)
        send.assert_awaited_once()
        mock_ctx.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_does_not_retry_on_429_other_code(self, mock_ctx):
        """429 without code 40062 is not retried by this helper."""
        send = AsyncMock(side_effect=_make_http_exception(429, code=20016))
        with pytest.raises(discord.HTTPException):
            await bot_utils.send_with_retry(mock_ctx, send)
        send.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_exhausts_retries_then_raises(self, mock_ctx):
        """All attempts fail with 500 → final attempt's exception propagates."""
        send = AsyncMock(side_effect=_make_http_exception(500))
        with patch("src.bot.tools.bot_utils.asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(discord.HTTPException):
                await bot_utils.send_with_retry(mock_ctx, send, max_attempts=3)
        assert send.await_count == 3
        assert mock_ctx.send.call_count == 1

    @pytest.mark.asyncio
    async def test_notice_failure_does_not_break_retry(self, mock_ctx):
        """If the retry notice itself fails, retry loop continues silently."""
        mock_ctx.send.side_effect = _make_http_exception(500)
        send = AsyncMock(side_effect=[_make_http_exception(500), "ok"])
        with patch("src.bot.tools.bot_utils.asyncio.sleep", new_callable=AsyncMock):
            result = await bot_utils.send_with_retry(mock_ctx, send)
        assert result == "ok"
        assert send.await_count == 2


class TestPaginatorExpiredButtons:
    """Previous/next on a paginator whose pages are gone from memory and the database."""

    @staticmethod
    def _expired_view_and_interaction():
        view = EmbedPaginatorView()
        interaction = MagicMock()
        interaction.message.id = 999
        interaction.response.send_message = AsyncMock()
        interaction.response.edit_message = AsyncMock()
        return view, interaction

    @pytest.mark.asyncio
    @pytest.mark.parametrize("button_name", ["previous_button", "next_button"])
    @patch("src.bot.tools.bot_utils.EmbedPagesDal")
    async def test_expired_pagination_does_not_move(self, mock_dal_class, button_name):
        mock_dal_class.return_value.get_embed_pages = AsyncMock(return_value=None)
        view, interaction = self._expired_view_and_interaction()

        button = getattr(view, button_name)
        await button.callback(interaction)

        interaction.response.send_message.assert_awaited_once_with("This pagination has expired.", ephemeral=True)
        interaction.response.edit_message.assert_not_awaited()
        assert view.current_page == 0


@pytest.mark.asyncio
async def test_send_paginated_embed_keeps_existing_footer_text():
    embed = discord.Embed(title="T", color=discord.Color.green())
    embed.set_footer(text="2024-01-01 UTC")
    for i in range(30):
        embed.add_field(name=f"f{i}", value="v")
    ctx = MagicMock()
    ctx.message.author.id = 1
    with patch("src.bot.tools.bot_utils.EmbedPaginatorView") as mock_view:
        mock_view.return_value.send_and_save = AsyncMock()
        await bot_utils.send_paginated_embed(ctx, embed)
    pages = mock_view.call_args[0][0]
    assert [p.footer.text for p in pages] == ["2024-01-01 UTC | Page 1/2", "2024-01-01 UTC | Page 2/2"]


class TestInlineEmbed:
    """Test inline_embed and the send functions that use it."""

    @pytest.fixture
    def mock_ctx(self):
        ctx = MagicMock()
        ctx.send = AsyncMock()
        ctx.bot.settings = {"bot": {"EmbedColor": discord.Color.green()}}
        ctx.message.author.display_name = "User"
        ctx.message.author.display_avatar.url = "https://example.com/a.png"
        return ctx

    def test_formats_description_and_fields(self):
        embed = discord.Embed(description="text")
        embed.add_field(name="Name", value="value", inline=False)
        embed.add_field(name="Empty", value="")

        result = bot_utils.inline_embed(embed)

        assert result is embed
        assert embed.description == "`text`"
        assert [(f.name, f.value, f.inline) for f in embed.fields] == [
            ("Name", "`value`", False),
            ("Empty", "", True),
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("inline", "expected"), [(True, "`text`"), (False, "text")])
    async def test_send_embed(self, mock_ctx, inline, expected):
        await bot_utils.send_embed(mock_ctx, discord.Embed(description="text"), inline=inline)
        assert mock_ctx.send.call_args.kwargs["embed"].description == expected

    @pytest.mark.asyncio
    async def test_send_msg_to_system_channel(self):
        server = MagicMock()
        server.system_channel.send = AsyncMock()
        await bot_utils.send_msg_to_system_channel(MagicMock(), server, discord.Embed(description="joined"))
        assert server.system_channel.send.call_args.kwargs["embed"].description == "`joined`"
