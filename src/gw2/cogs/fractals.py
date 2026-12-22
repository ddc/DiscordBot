import asyncio
import discord
import re
from discord.ext import commands
from src.bot.tools import bot_utils, chat_formatting
from src.database.dal.gw2.gw2_key_dal import Gw2KeyDal
from src.gw2.cogs.gw2 import GuildWars2
from src.gw2.constants import gw2_messages, gw2_variables
from src.gw2.tools import gw2_utils
from src.gw2.tools.gw2_client import Gw2Client
from src.gw2.tools.gw2_cooldowns import GW2CoolDowns
from typing import Final

_DAILY_TIER: Final = re.compile(r"^Daily Tier (\d) (.+)$")
_RECOMMENDED: Final = re.compile(r"^Daily Recommended Fractal.*Scale (\d+)$")


class GW2Fractals(GuildWars2):
    """Guild Wars 2 fractal dailies, weeklies and completed levels."""

    def __init__(self, bot):
        super().__init__(bot)


@GW2Fractals.gw2.command()
@commands.cooldown(1, GW2CoolDowns.Fractals.seconds, commands.BucketType.user)
async def fractals(ctx):
    """Display today's fractals and your fractal progress.

    Required API permissions: account, progression

    Usage:
        gw2 fractals
    """

    gw2_key_dal = Gw2KeyDal(ctx.bot.db_session, ctx.bot.log)
    rs = await gw2_key_dal.get_api_key_by_user(ctx.message.author.id)
    if not rs:
        msg = gw2_messages.Key.NO_API_KEY
        msg += gw2_messages.Key.add_info_help(ctx.prefix)
        msg += gw2_messages.Key.more_info_help(ctx.prefix)
        return await bot_utils.send_error_msg(ctx, msg)

    missing = gw2_utils.get_missing_permissions(rs[0]["permissions"], "account", "progression")
    if missing:
        return await gw2_utils.send_missing_permissions(ctx, gw2_messages.Fractals.TITLE, missing)

    api_key = str(rs[0]["key"])
    progress_msg = await gw2_utils.send_progress_embed(ctx)
    try:
        gw2_api = Gw2Client(ctx.bot)
        category_uri = f"{gw2_variables.API_ACHIEVEMENTS_CATEGORIES}/{gw2_variables.FRACTAL_DAILY_CATEGORY_ID}"
        account, user_achievements, category = await asyncio.gather(
            gw2_api.call_api(gw2_variables.API_ACCOUNT, api_key),
            gw2_api.call_api(gw2_variables.API_ACCOUNT_ACHIEVEMENTS, api_key),
            gw2_api.call_api(category_uri),
        )
        ids = ",".join(map(str, (*category["achievements"], *gw2_variables.FRACTAL_WEEKLY_ACHIEVEMENT_IDS)))
        achievements = await gw2_api.call_api(f"{gw2_variables.API_ACHIEVEMENTS}?ids={ids}")
        embed = _build_fractals_embed(ctx, account, user_achievements, achievements)
    except Exception as e:
        await progress_msg.delete()
        await bot_utils.send_error_msg(ctx, e)
        return ctx.bot.log.error(ctx, e)

    await progress_msg.delete()
    await bot_utils.send_embed(ctx, embed)
    return None


def _build_fractals_embed(ctx, account: dict, user_achievements: list[dict], achievements: list[dict]) -> discord.Embed:
    progress = {ach["id"]: ach for ach in user_achievements}
    levels = gw2_utils.get_completed_fractal_levels(user_achievements)
    embed = discord.Embed(title=gw2_messages.Fractals.TITLE, color=ctx.bot.settings["gw2"]["EmbedColor"])
    embed.set_author(name=ctx.message.author.display_name, icon_url=ctx.message.author.display_avatar.url)

    sections = (
        (gw2_messages.Fractals.TODAY, _daily_lines(achievements, progress)),
        (gw2_messages.Fractals.RECOMMENDED, _recommended_line(achievements, progress)),
        (gw2_messages.Fractals.WEEKLY, _weekly_lines(achievements, progress)),
        (gw2_messages.Fractals.HIGHEST_LEVEL, chat_formatting.inline(str(account["fractal_level"]))),
        (
            f"{gw2_messages.Fractals.LEVELS_COMPLETED} ({len(levels)}/{gw2_variables.FRACTAL_MAX_LEVEL})",
            _completed_lines(levels),
        ),
    )
    for name, value in sections:
        embed.add_field(name=name, value=value or chat_formatting.inline("None"), inline=False)
    embed.set_footer(text=f"{bot_utils.get_current_date_time_str_long()} UTC")
    return embed


def _is_done(progress: dict[int, dict], achievement_id: int) -> bool:
    return bool(progress.get(achievement_id, {}).get("done"))


def _daily_lines(achievements: list[dict], progress: dict[int, dict]) -> str:
    """List today's fractals with the highest tier completed."""
    highest_done: dict[str, int] = {}
    for achievement in achievements:
        if match := _DAILY_TIER.match(achievement["name"]):
            tier, name = int(match[1]), match[2]
            done_tier = tier if _is_done(progress, achievement["id"]) else 0
            highest_done[name] = max(highest_done.get(name, 0), done_tier)
    return "\n".join(
        chat_formatting.inline(name) + (f" ✅ T{tier}" if tier else "") for name, tier in sorted(highest_done.items())
    )


def _recommended_line(achievements: list[dict], progress: dict[int, dict]) -> str:
    recommended = sorted(
        (int(match[1]), _is_done(progress, achievement["id"]))
        for achievement in achievements
        if (match := _RECOMMENDED.match(achievement["name"]))
    )
    return " · ".join(chat_formatting.inline(str(level)) + (" ✅" if done else "") for level, done in recommended)


def _weekly_lines(achievements: list[dict], progress: dict[int, dict]) -> str:
    by_id = {achievement["id"]: achievement for achievement in achievements}
    lines = []
    for tier, achievement_id in enumerate(gw2_variables.FRACTAL_WEEKLY_ACHIEVEMENT_IDS, start=1):
        if achievement_id not in by_id:
            continue
        current = progress.get(achievement_id, {}).get("current", 0)
        total = by_id[achievement_id]["tiers"][-1]["count"]
        done = " ✅" if _is_done(progress, achievement_id) else ""
        lines.append(f"T{tier}: {chat_formatting.inline(f'{current}/{total}')}{done}")
    return "\n".join(lines)


def _completed_lines(levels: list[int]) -> str:
    """List the completed levels grouped by tier."""
    size = gw2_variables.FRACTAL_TIER_SIZE
    lines = []
    for tier in range(len(gw2_variables.FRACTAL_TIER_ACHIEVEMENT_IDS)):
        in_tier = [level for level in levels if (level - 1) // size == tier]
        if in_tier:
            lines.append(f"T{tier + 1} ({len(in_tier)}/{size}): {gw2_utils.format_fractal_levels(in_tier)}")
    return "\n".join(lines)


async def setup(bot):
    bot.remove_command("gw2")
    await bot.add_cog(GW2Fractals(bot))
