"""Tests for the GW2 fractals cog."""

import pytest
from src.gw2.cogs.fractals import GW2Fractals, fractals, setup
from src.gw2.cogs.gw2 import GuildWars2
from src.gw2.constants import gw2_messages
from src.gw2.tools import gw2_utils
from unittest.mock import AsyncMock, MagicMock, patch

MODULE = "src.gw2.cogs.fractals"
ACHIEVEMENTS = [
    {"id": 10, "name": "Daily Tier 1 Chaos"},
    {"id": 11, "name": "Daily Tier 4 Chaos"},
    {"id": 12, "name": "Daily Tier 1 Nightmare"},
    {"id": 13, "name": "Daily Recommended Fractal\u2014Scale 64"},
    {"id": 14, "name": "Daily Recommended Fractal\u2014Scale 18"},
    {"id": 15, "name": "Something New"},
    {"id": 5453, "name": "Initiate Fractal Fighter", "tiers": [{"count": 15, "points": 0}]},
    {"id": 5441, "name": "Adept Fractal Fighter", "tiers": [{"count": 12, "points": 0}]},
    {"id": 5448, "name": "Expert Fractal Fighter", "tiers": [{"count": 9, "points": 0}]},
]
PROGRESS = [
    {"id": 10, "current": 1, "max": 1, "done": True},
    {"id": 11, "current": 1, "max": 1, "done": True},
    {"id": 14, "current": 1, "max": 1, "done": True},
    {"id": 5453, "current": 15, "max": 15, "done": True},
    {"id": 5441, "current": 3, "max": 12, "done": False},
    {"id": 2965, "bits": [0, 4, 19], "current": 3, "max": 25, "done": False},
]


@pytest.fixture
def ctx():
    ctx = MagicMock(prefix="!")
    ctx.bot.settings = {"gw2": {"EmbedColor": 0x00FF00}}
    ctx.message.author.display_name = "TestUser"
    ctx.message.author.display_avatar.url = "https://example.com/avatar.png"
    return ctx


async def _run(ctx, key_rows, error=None):
    async def call_api(uri, key=None):
        if error:
            raise error
        if uri == "account":
            return {"fractal_level": 20}
        if uri == "account/achievements":
            return PROGRESS
        if uri.startswith("achievements/categories"):
            return {"achievements": [10, 11, 12, 13, 14, 15]}
        return ACHIEVEMENTS

    with (
        patch(f"{MODULE}.Gw2KeyDal") as mock_dal,
        patch(f"{MODULE}.Gw2Client") as mock_client,
        patch(f"{MODULE}.gw2_utils.send_progress_embed", new_callable=AsyncMock) as mock_progress,
        patch(f"{MODULE}.bot_utils.send_embed", new_callable=AsyncMock) as mock_send,
        patch(f"{MODULE}.bot_utils.send_error_msg", new_callable=AsyncMock) as mock_error,
    ):
        mock_dal.return_value.get_api_key_by_user = AsyncMock(return_value=key_rows)
        mock_client.return_value.call_api = AsyncMock(side_effect=call_api)
        await fractals(ctx)
        return mock_send, mock_error, mock_progress


@pytest.mark.asyncio
async def test_no_api_key(ctx):
    _, mock_error, _ = await _run(ctx, [])
    assert gw2_messages.Key.NO_API_KEY in mock_error.call_args[0][1]


@pytest.mark.asyncio
async def test_missing_permission(ctx):
    mock_send, _, mock_progress = await _run(ctx, [{"key": "k", "permissions": "account"}])
    embed = mock_send.call_args[0][1]
    assert embed.title == gw2_messages.Fractals.TITLE
    assert embed.description == "`Need progression permission`"
    mock_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_embed_content(ctx):
    mock_send, mock_error, mock_progress = await _run(ctx, [{"key": "k", "permissions": "account,progression"}])
    mock_error.assert_not_awaited()
    mock_progress.return_value.delete.assert_awaited_once()
    fields = {f.name: f.value for f in mock_send.call_args[0][1].fields}
    assert fields[gw2_messages.Fractals.TODAY] == "`Chaos` ✅ T4\n`Nightmare`"
    assert fields[gw2_messages.Fractals.RECOMMENDED] == "`18` ✅ · `64`"
    assert fields[gw2_messages.Fractals.WEEKLY] == "T1: `15/15` ✅\nT2: `3/12`\nT3: `0/9`"
    assert fields[gw2_messages.Fractals.HIGHEST_LEVEL] == "`20`"
    assert fields[f"{gw2_messages.Fractals.LEVELS_COMPLETED} (3/100)"] == "T1 (3/25): `1, 5, 20`"


@pytest.mark.asyncio
async def test_api_error(ctx):
    err = RuntimeError("boom")
    mock_send, mock_error, mock_progress = await _run(ctx, [{"key": "k", "permissions": "account,progression"}], err)
    mock_error.assert_awaited_once_with(ctx, err)
    mock_send.assert_not_awaited()
    mock_progress.return_value.delete.assert_awaited_once()


@pytest.mark.asyncio
async def test_setup():
    bot = MagicMock(add_cog=AsyncMock())
    await setup(bot)
    bot.remove_command.assert_called_once_with("gw2")
    cog = bot.add_cog.call_args[0][0]
    assert isinstance(cog, GW2Fractals)
    assert isinstance(cog, GuildWars2)


class TestCompletedFractalLevels:
    def test_done_without_bits_counts_the_whole_tier(self):
        assert gw2_utils.get_completed_fractal_levels([{"id": 2894, "done": True}]) == list(range(26, 51))

    def test_all_levels_fit_in_one_field(self):
        done = [{"id": aid, "done": True} for aid in (2965, 2894, 2217, 2415)]
        levels = gw2_utils.get_completed_fractal_levels(done)
        assert levels == list(range(1, 101))
        assert len(gw2_utils.format_fractal_levels(levels)) <= 1024

    def test_none_completed(self):
        assert gw2_utils.format_fractal_levels(gw2_utils.get_completed_fractal_levels([])) == "`None`"
