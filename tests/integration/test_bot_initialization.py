import discord
import pytest
from aiohttp import ClientSession
from src.bot.constants import variables
from src.bot.discord_bot import Bot
from src.database.dal.bot.bot_configs_dal import BotConfigsDal
from types import SimpleNamespace
lazy from src.__main__ import _create_bot_activity, _get_bot_description, _get_command_prefix, _get_saved_game

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_get_command_prefix_from_db(db_session, log):

    prefix = await _get_command_prefix(db_session, log)
    assert prefix == variables.PREFIX


async def test_get_command_prefix_after_update(db_session, log):

    dal = BotConfigsDal(db_session, log)
    await dal.update_bot_prefix("?")
    prefix = await _get_command_prefix(db_session, log)
    assert prefix == "?"


async def test_saved_game_survives_restart(db_session, log, monkeypatch):
    monkeypatch.setattr("src.__main__.get_bot_settings", lambda: SimpleNamespace(exclusive_users=""))
    await BotConfigsDal(db_session, log).update_bot_game("testGame")
    activity = _create_bot_activity("!", await _get_saved_game(db_session, log))
    assert activity.name == "testGame | !help"


async def test_saved_description_survives_restart(db_session, log):
    assert await _get_bot_description(db_session, log) == variables.DESCRIPTION
    await BotConfigsDal(db_session, log).update_bot_description("My bot")
    assert await _get_bot_description(db_session, log) == "My bot"


async def test_bot_init_with_real_session(db_session, log):
    async with ClientSession() as aiosession:
        bot = Bot(
            command_prefix="!",
            intents=discord.Intents.default(),
            aiosession=aiosession,
            db_session=db_session,
            log=log,
        )
        assert bot.db_session is db_session
        assert bot.command_prefix == "!"
        assert isinstance(bot.settings, dict)
        assert "bot" in bot.settings
        assert "gw2" in bot.settings
        await bot.close()


async def test_bot_settings_loaded(db_session, log):
    async with ClientSession() as aiosession:
        bot = Bot(
            command_prefix="!",
            intents=discord.Intents.default(),
            aiosession=aiosession,
            db_session=db_session,
            log=log,
        )
        assert "BGActivityTimer" in bot.settings["bot"]
        assert "AllowedDMCommands" in bot.settings["bot"]
        assert "EmbedColor" in bot.settings["bot"]
        assert "EmbedColor" in bot.settings["gw2"]
        await bot.close()
