import discord
from discord.ext import commands
from src.bot.tools import bot_utils, chat_formatting
from src.database.dal.gw2.gw2_configs_dal import Gw2ConfigsDal
from src.database.dal.gw2.gw2_key_dal import Gw2KeyDal
from src.database.dal.gw2.gw2_session_chars_dal import Gw2SessionCharDeathsDal
from src.database.dal.gw2.gw2_sessions_dal import Gw2SessionsDal
from src.gw2.cogs.gw2 import GuildWars2
from src.gw2.constants import gw2_messages, gw2_variables
from src.gw2.constants.gw2_currencies import WALLET_DISPLAY_NAMES
from src.gw2.tools import gw2_utils
from src.gw2.tools.gw2_client import Gw2Client
from src.gw2.tools.gw2_cooldowns import GW2CoolDowns


class GW2Session(GuildWars2):
    """Guild Wars 2 commands for player session tracking."""

    def __init__(self, bot):
        super().__init__(bot)


@GW2Session.gw2.command()
@commands.guild_only()
@commands.cooldown(1, GW2CoolDowns.Session.seconds, commands.BucketType.user)
async def session(ctx):
    """Display information about your last Guild Wars 2 game session.

    Required API permissions: Account, Characters, Progression, Wallet

    Requirements:
        1) Start Discord, make sure you are not set to invisible
        2) Add GW2 API Key (gw2 key add api_key)
        3) Show on Discord that you are playing Guild Wars 2
        4) Start GW2

    Usage:
        gw2 session
    """

    user_id = ctx.message.author.id
    gw2_key_dal = Gw2KeyDal(ctx.bot.db_session, ctx.bot.log)
    rs_api_key = await gw2_key_dal.get_api_key_by_user(user_id)
    if not rs_api_key:
        msg = gw2_messages.Key.NO_API_KEY
        msg += gw2_messages.Key.add_info_help(ctx.prefix)
        msg += gw2_messages.Key.more_info_help(ctx.prefix)
        return await bot_utils.send_error_msg(ctx, msg)

    gw2_configs = Gw2ConfigsDal(ctx.bot.db_session, ctx.bot.log)
    rs_gw2_sc = await gw2_configs.get_gw2_server_configs(ctx.guild.id)
    if not rs_gw2_sc or not rs_gw2_sc[0]["session"]:
        return await bot_utils.send_warning_msg(ctx, gw2_messages.Session.not_active(ctx.prefix))

    api_key = rs_api_key[0]["key"]
    gw2_server = rs_api_key[0]["server"]

    key_permissions = rs_api_key[0]["permissions"]
    missing = gw2_utils.get_missing_permissions(key_permissions, "account", "progression", "wallet")

    gw2_session_dal = Gw2SessionsDal(ctx.bot.db_session, ctx.bot.log)
    rs_session = await gw2_session_dal.get_user_last_session(user_id)
    if not rs_session:
        if missing:
            return await gw2_utils.send_missing_permissions(ctx, gw2_messages.Session.TITLE, missing)
        return await bot_utils.send_error_msg(ctx, gw2_messages.Session.NO_SESSION_FOUND)

    is_playing = _is_user_playing_gw2(ctx)
    if rs_session[0]["end"] is None:
        resolved = await _resolve_open_session(ctx, gw2_session_dal, rs_session, api_key, user_id, is_playing, missing)
        if resolved is None:
            return None  # a reply was already sent
        rs_session, rs_end, is_live_snapshot, progress_msg = resolved
    else:
        rs_end = rs_session[0]["end"]
        is_live_snapshot = False
        progress_msg = await gw2_utils.send_progress_embed(
            ctx, "Please wait, I'm fetching your session data... (this may take a moment)"
        )
    rs_start = rs_session[0]["start"]

    try:
        # Use JSONB date fields for session duration
        start_time = bot_utils.convert_str_to_datetime_short(rs_start["date"])
        end_time = bot_utils.convert_str_to_datetime_short(rs_end["date"])

        time_passed = gw2_utils.get_time_passed(start_time, end_time)
        player_wait_minutes = 1
        if not is_live_snapshot and time_passed.hours == 0 and time_passed.minutes < player_wait_minutes:
            wait_time = str(player_wait_minutes - time_passed.minutes)
            m = "minute" if wait_time == "1" else "minutes"
            await progress_msg.delete()
            return await gw2_utils.send_msg(
                ctx,
                f"{gw2_messages.Session.BOT_STILL_UPDATING}\n {gw2_messages.Session.WAITING_TIME}: `{wait_time} {m}`",
            )

        embed = _build_session_embed(
            ctx, rs_session[0]["acc_name"], gw2_server, rs_start, time_passed, is_live_snapshot
        )
        await _add_session_stat_fields(ctx, embed, api_key, user_id, rs_start, rs_end, is_live_snapshot)
        _add_missing_permission_fields(embed, key_permissions)

        if not is_live_snapshot and is_playing:
            still_playing_msg = f"{ctx.message.author.mention}\n {gw2_messages.Session.USER_STILL_PLAYING}"
            await gw2_utils.end_session(ctx.bot, ctx.message.author, api_key, skip_delay=True)
            await ctx.send(still_playing_msg)

        await progress_msg.delete()
        await bot_utils.send_paginated_embed(ctx, embed)
    except Exception as e:
        await progress_msg.delete()
        await bot_utils.send_error_msg(ctx, e)
        return ctx.bot.log.error(ctx, e)
    return None


def _add_missing_permission_fields(embed: discord.Embed, key_permissions: str) -> None:
    """Add a message to each session section that the API key cannot read."""
    sections = (
        ("characters", gw2_messages.Session.TIMES_YOU_DIED),
        ("progression", gw2_messages.Session.WVW_STATS),
        ("wallet", gw2_messages.Session.WALLET),
    )
    granted = gw2_utils.parse_permissions(key_permissions)
    for permission, name in sections:
        if permission not in granted:
            embed.add_field(name=name, value=gw2_utils.need_permission(permission), inline=False)


async def _resolve_open_session(ctx, gw2_session_dal, rs_session, api_key, user_id, is_playing, missing=None):
    """Get end data for a session whose end hasn't been recorded yet.

    Returns (rs_session, rs_end, is_live_snapshot, progress_msg), or None when a reply was already sent.
    """
    if is_playing:
        # User is still playing - fetch live snapshot from API without saving to DB
        progress_msg = await gw2_utils.send_progress_embed(ctx)
        live_stats = await gw2_utils.get_user_stats(ctx.bot, api_key)
        if not live_stats:
            await progress_msg.delete()
            if missing:
                await gw2_utils.send_missing_permissions(ctx, gw2_messages.Session.TITLE, missing)
            else:
                await gw2_utils.send_msg(ctx, gw2_messages.Session.IN_PROGRESS)
            return None
        live_stats["date"] = bot_utils.convert_datetime_to_str_short(bot_utils.get_current_date_time())
        return rs_session, live_stats, True, progress_msg

    if gw2_utils.is_session_ending(user_id):
        # Background end_session is still waiting for the API cache to refresh
        await bot_utils.send_warning_msg(ctx, _session_ending_msg(user_id))
        return None

    # End data missing, user stopped playing, no background task - finalize now
    progress_msg = await gw2_utils.send_progress_embed(ctx)
    await gw2_utils.end_session(ctx.bot, ctx.message.author, api_key, skip_delay=True)
    rs_session = await gw2_session_dal.get_user_last_session(user_id)
    if not rs_session or rs_session[0]["end"] is None:
        await progress_msg.delete()
        if missing:
            await gw2_utils.send_missing_permissions(ctx, gw2_messages.Session.TITLE, missing)
        else:
            await bot_utils.send_error_msg(ctx, gw2_messages.Session.BOT_STILL_UPDATING)
        return None
    return rs_session, rs_session[0]["end"], False, progress_msg


def _session_ending_msg(user_id: int) -> str:
    msg = gw2_messages.Session.END_PROCESSING
    remaining = gw2_utils.get_session_end_remaining_seconds(user_id)
    if remaining is not None and remaining > 0:
        m, s = divmod(remaining, 60)
        time_str = f"{m}m {s}s" if m > 0 else f"{s}s"
        msg += f"\n{gw2_messages.Session.WAITING_TIME}: `{time_str}`"
    return msg


def _build_session_embed(ctx, acc_name, gw2_server, rs_start, time_passed, is_live_snapshot) -> discord.Embed:
    session_date = rs_start["date"].split()[0]
    title_suffix = " (Live)" if is_live_snapshot else ""
    embed = discord.Embed(color=ctx.bot.settings["gw2"]["EmbedColor"])
    embed.set_author(
        name=f"{ctx.message.author.display_name}'s {gw2_messages.Session.TITLE} ({session_date}){title_suffix}",
        icon_url=ctx.message.author.display_avatar.url,
    )
    embed.add_field(name=gw2_messages.Session.ACCOUNT_NAME, value=chat_formatting.inline(acc_name))
    embed.add_field(name=gw2_messages.Session.SERVER, value=chat_formatting.inline(gw2_server))

    # Play time from DB timestamps (session duration)
    play_time_str = gw2_utils.format_seconds_to_time(int(time_passed.timedelta.total_seconds()))
    embed.add_field(name=gw2_messages.Session.PLAY_TIME, value=chat_formatting.inline(play_time_str))

    footer_text = f"{bot_utils.get_current_date_time_str_long()} UTC"
    if is_live_snapshot:
        footer_text += f"\n{gw2_messages.Session.USER_STILL_PLAYING}"
    embed.set_footer(icon_url=ctx.bot.user.avatar.url if ctx.bot.user.avatar else None, text=footer_text)
    return embed


async def _add_session_stat_fields(ctx, embed, api_key, user_id, rs_start, rs_end, is_live_snapshot) -> None:
    """Add gold, deaths, WvW and wallet diffs between session start and end."""
    _add_gold_field(embed, rs_start, rs_end)

    if is_live_snapshot:
        char_deaths = await _build_live_char_deaths(ctx, api_key, user_id)
    else:
        gw2_session_chars_dal = Gw2SessionCharDeathsDal(ctx.bot.db_session, ctx.bot.log)
        char_deaths = await gw2_session_chars_dal.get_char_deaths(user_id)
    if char_deaths:
        _add_deaths_field(embed, char_deaths)

    _add_wvw_stats(embed, rs_start, rs_end)
    # All wallet currencies (except gold, handled above)
    _add_wallet_currency_fields(embed, rs_start, rs_end)


def _is_user_playing_gw2(ctx) -> bool:
    """Check if the user is currently playing GW2 by checking all activities."""
    if isinstance(ctx.channel, discord.DMChannel):
        return False
    member = ctx.message.author
    if not hasattr(member, "activities"):
        return False
    for activity in member.activities:
        if (
            activity.type is not discord.ActivityType.custom
            and gw2_messages.Gw2.FULL_NAME.lower() in str(activity.name).lower()
        ):
            return True
    return False


async def _build_live_char_deaths(ctx, api_key: str, user_id: int) -> list[dict] | None:
    """Build char deaths for live snapshot by merging DB start deaths with current API data."""
    gw2_session_chars_dal = Gw2SessionCharDeathsDal(ctx.bot.db_session, ctx.bot.log)
    db_char_deaths = await gw2_session_chars_dal.get_char_deaths(user_id)
    if not db_char_deaths:
        return None

    try:
        gw2_api = Gw2Client(ctx.bot)
        characters_data = await gw2_api.call_api(f"{gw2_variables.API_CHARACTERS}?ids=all", api_key)
    except Exception:
        return None

    api_deaths = {char["name"]: char["deaths"] for char in characters_data}
    for row in db_char_deaths:
        if row["name"] in api_deaths:
            row["end"] = api_deaths[row["name"]]

    return db_char_deaths


def _add_gold_field(embed: discord.Embed, rs_start: dict, rs_end: dict) -> None:
    """Add gold gained/lost field to embed."""
    if "gold" not in rs_start or "gold" not in rs_end:
        return
    start_gold = rs_start["gold"]
    end_gold = rs_end["gold"]
    if start_gold != end_gold:
        diff = end_gold - start_gold
        full_gold = str(diff)
        formatted_gold = gw2_utils.format_gold(full_gold)
        if diff > 0:
            embed.add_field(
                name="Gold",
                value=chat_formatting.inline(f"+{formatted_gold}"),
                inline=False,
            )
        elif diff < 0:
            final_result = f"{formatted_gold}"
            if formatted_gold[0] != "-":
                final_result = f"-{formatted_gold}"
            embed.add_field(name="Gold", value=chat_formatting.inline(str(final_result)), inline=False)


def _add_deaths_field(embed: discord.Embed, char_deaths: list[dict]) -> None:
    """Add deaths field to embed.

    Each row has start and end deaths; skip chars where end is None.
    """
    death_lines: list[str] = []
    total_deaths = 0

    for char in char_deaths:
        if char["end"] is None:
            continue
        if char["start"] != char["end"]:
            time_deaths = int(char["end"]) - int(char["start"])
            total_deaths += time_deaths
            death_lines.append(f"{char['name']} ({char['profession']}): {time_deaths}")

    if death_lines:
        death_lines.append(f"Total: {total_deaths}")
        value = "\n".join(death_lines)
        # Truncate if it would exceed Discord's 1024-char field value limit
        if len(value) > 1020:
            value = value[:1017] + "..."
        embed.add_field(
            name=gw2_messages.Session.TIMES_YOU_DIED,
            value=chat_formatting.inline(value),
            inline=False,
        )


def _add_wvw_stats(embed: discord.Embed, rs_start: dict, rs_end: dict) -> None:
    """Add WvW achievement-based stats to embed."""
    wvw_fields = [
        ("wvw_rank", gw2_messages.Session.WVW_RANKS),
        ("yaks", gw2_messages.Session.YAKS_KILLED),
        ("yaks_scorted", gw2_messages.Session.YAKS_ESCORTED),
        ("players", gw2_messages.Session.PLAYERS_KILLED),
        ("keeps", gw2_messages.Session.KEEPS_CAPTURED),
        ("towers", gw2_messages.Session.TOWERS_CAPTURED),
        ("camps", gw2_messages.Session.CAMPS_CAPTURED),
        ("castles", gw2_messages.Session.SMC_CAPTURED),
    ]

    for stat_key, field_name in wvw_fields:
        if stat_key not in rs_start or stat_key not in rs_end:
            continue
        start_val = rs_start[stat_key]
        end_val = rs_end[stat_key]
        if start_val != end_val:
            diff = end_val - start_val
            embed.add_field(name=field_name, value=chat_formatting.inline(str(diff)))


def _add_wallet_currency_fields(embed: discord.Embed, rs_start: dict, rs_end: dict) -> None:
    """Add wallet currency fields to embed (all except gold, which has special formatting).

    Each changed currency gets its own inline field for clean Discord rendering.
    """
    for stat_key, display_name in WALLET_DISPLAY_NAMES.items():
        if stat_key == "gold":
            continue
        if stat_key not in rs_start or stat_key not in rs_end:
            continue

        start_val = rs_start[stat_key]
        end_val = rs_end[stat_key]
        if start_val != end_val:
            diff = end_val - start_val
            embed.add_field(
                name=display_name,
                value=chat_formatting.inline(f"+{diff}" if diff > 0 else str(diff)),
                inline=True,
            )


async def setup(bot):
    bot.remove_command("gw2")
    await bot.add_cog(GW2Session(bot))
