import asyncio
import discord
import random
import sys
import time
import traceback
from aiohttp import ClientSession
from ddcdatabases import PostgreSQL
from pythonlogs import TimedRotatingLog
from src.bot.constants import messages, variables
from src.bot.constants.settings import get_bot_settings
from src.bot.discord_bot import Bot
from src.bot.tools import bot_utils
from src.bot.tools.custom_help import CustomHelpCommand
from src.database.dal.bot.bot_configs_dal import BotConfigsDal


async def _get_command_prefix(database_session, log) -> str:
    """Get command prefix from database or use default."""
    try:
        bot_configs_dal = BotConfigsDal(database_session, log)
        db_prefix = await bot_configs_dal.get_bot_prefix()
        return db_prefix or variables.PREFIX
    except Exception as e:
        log.warning(f"{messages.Bot.INIT_PREFIX_FAILED}: {e}")
        return variables.PREFIX


async def _get_saved_game(database_session, log) -> str | None:
    """Get the saved bot game from database."""
    try:
        bot_configs_dal = BotConfigsDal(database_session, log)
        return await bot_configs_dal.get_bot_game()
    except Exception as e:
        log.warning(f"{messages.Bot.INIT_GAME_FAILED}: {e}")
        return None


async def _get_bot_description(database_session, log) -> str:
    """Get bot description from database or use default."""
    try:
        bot_configs_dal = BotConfigsDal(database_session, log)
        db_description = await bot_configs_dal.get_bot_description()
        return db_description or variables.DESCRIPTION
    except Exception as e:
        log.warning(f"{messages.Bot.INIT_DESCRIPTION_FAILED}: {e}")
        return variables.DESCRIPTION


def _create_bot_activity(command_prefix: str, saved_game: str | None = None) -> discord.Game:
    """Create bot activity/status."""
    help_cmd = f"{command_prefix}help"

    # Check if bot is in exclusive mode
    bot_settings = get_bot_settings()
    exclusive_users = bot_settings.exclusive_users

    if exclusive_users:
        game_desc = f"PRIVATE BOT | {help_cmd}"
    elif saved_game:
        game_desc = f"{saved_game} | {help_cmd}"
    else:
        system_random = random.SystemRandom()
        game = system_random.choice(variables.GAMES_INCLUDED)
        game_desc = f"{game} | {help_cmd}"

    return discord.Game(name=game_desc)


async def main() -> None:
    """Main bot initialization and startup function."""

    # using .env file, no log arguments needed
    log = TimedRotatingLog()

    try:
        # Validate bot token early
        bot_token = get_bot_settings().token
        if not bot_token:
            log.error(messages.Bot.MISSING_ENV_VAR)
            sys.exit(1)

        async with ClientSession() as client_session, PostgreSQL() as database_session:
            # Get configuration
            command_prefix = await _get_command_prefix(database_session, log)
            saved_game = await _get_saved_game(database_session, log)
            activity = _create_bot_activity(command_prefix, saved_game)
            description = await _get_bot_description(database_session, log)

            # Configure bot
            bot_kwargs = {
                "command_prefix": command_prefix,
                "activity": activity,
                "intents": discord.Intents.all(),
                "help_command": CustomHelpCommand(dm_help=variables.DM_HELP_COMMAND),
                "description": description,
                "owner_id": int(variables.AUTHOR_ID),
                "aiosession": client_session,
                "db_session": database_session,
                "log": log,
            }

            async with Bot(**bot_kwargs) as bot:
                try:
                    bot_utils.init_background_tasks(bot)
                    await bot.start(bot_token)
                except discord.LoginFailure as e:
                    log.error(f"{messages.Bot.LOGIN_FAILED}: {e}")
                    formatted_lines = traceback.format_exc().splitlines()
                    for line in formatted_lines:
                        if line.startswith("discord"):
                            log.error(line)
                except Exception as e:
                    log.error(f"{messages.Bot.TERMINATED} | {e}")
                    raise
                finally:
                    log.info(messages.Bot.CLOSING)
                    await bot.close()

    except Exception as e:
        log.error(f"{messages.Bot.FATAL_ERROR_MAIN}: {e}")
        raise


def run_bot() -> None:
    print(messages.Bot.starting(variables.TIME_BEFORE_START))
    time.sleep(variables.TIME_BEFORE_START)

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(messages.Bot.STOPPED_CTRTC)
    except Exception as ex:
        print(f"{messages.Bot.CRASHED}: {ex}")
        sys.exit(1)


if __name__ == "__main__":
    run_bot()
