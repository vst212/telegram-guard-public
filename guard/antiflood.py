import time
from collections import deque

from telegram import Update
from telegram.ext import CommandHandler, ContextTypes

from guard import state
from guard.i18n import tr
from guard.permissions import admin_only
from guard.utils import fmt_duration, is_user_admin, kick_user, log_event, mention, mute_user, name_of, parse_time, utc_ts


def _store(context) -> dict:
    return context.bot_data.setdefault("flood", {})


def _joins(context) -> dict:
    return context.bot_data.setdefault("raid_joins", {})


async def check_flood(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat = update.effective_chat
    user = update.effective_user
    if user is None:
        return False
    enabled = bool(await state.sget(context, chat.id, "antiflood_on", True))
    if not enabled:
        return False
    limit = int(await state.sget(context, chat.id, "flood_limit", 5))
    window = int(await state.sget(context, chat.id, "flood_time", 5))
    now = utc_ts()
    store = _store(context)
    dq = store.setdefault((chat.id, user.id), deque())
    dq.append(now)
    while dq and now - dq[0] > window:
        dq.popleft()
    if len(dq) < limit:
        return False
    dq.clear()
    action = await state.sget(context, chat.id, "flood_action", "mute")
    acted = False
    if action == "mute":
        dur = int(await state.sget(context, chat.id, "flood_mute_time", 600))
        from datetime import datetime, timezone

        until = datetime.fromtimestamp(now + dur, tz=timezone.utc)
        acted = await mute_user(context, chat.id, user.id, until)
        note = f"🔇 {mention(user.id, name_of(user))} muted {fmt_duration(dur)} for flooding." if acted else ""
    elif action == "kick":
        acted = await kick_user(context, chat.id, user.id)
        note = f"👢 {mention(user.id, name_of(user))} kicked for flooding." if acted else ""
    else:
        from guard.utils import ban_user

        acted = await ban_user(context, chat.id, user.id)
        note = f"🔨 {mention(user.id, name_of(user))} banned for flooding." if acted else ""
    if acted:
        from telegram.constants import ParseMode

        try:
            note = await tr(context, chat.id, "flood_" + {"mute": "m", "kick": "k", "ban": "b"}[action],
                            name=mention(user.id, name_of(user)), dur=fmt_duration(int(await state.sget(context, chat.id, "flood_mute_time", 600))))
            await context.bot.send_message(chat.id, note, parse_mode=ParseMode.HTML)
        except Exception:
            pass
        await log_event(
            context,
            f"🌊 <b>Flood {action}</b>\nChat: <code>{chat.id}</code>\nUser: <code>{user.id}</code>",
        )
    return acted


def register_join(context, chat_id: int) -> None:
    joins = _joins(context)
    dq = joins.setdefault(chat_id, deque())
    dq.append(utc_ts())


async def check_raid(update_or_none, context, chat_id: int) -> None:
    enabled = bool(await state.sget(context, chat_id, "antiraid_on", True))
    if not enabled:
        return
    window = int(await state.sget(context, chat_id, "raid_window", 60))
    max_joins = int(await state.sget(context, chat_id, "raid_max", 3))
    duration = int(await state.sget(context, chat_id, "raid_duration", 600))
    joins = _joins(context).setdefault(chat_id, deque())
    now = utc_ts()
    while joins and now - joins[0] > window:
        joins.popleft()
    already = float(await state.sget(context, chat_id, "ua_until", 0))
    if len(joins) >= max_joins and now >= already:
        joins.clear()
        await state.sset(context, chat_id, "ua_until", now + duration)
        try:
            from telegram.constants import ParseMode

            await context.bot.send_message(
                chat_id,
                await tr(context, chat_id, "raid_hit", n=max_joins, w=window, dur=fmt_duration(duration)),
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass
        await log_event(context, f"🛡 <b>Antiraid triggered</b>\nChat: <code>{chat_id}</code>")


async def cmd_antiflood(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    val = context.args[0].lower() if context.args else ""
    label = await tr(context, chat.id, "lbl_antiflood")
    if val in ("on", "off"):
        await state.sset(context, chat.id, "antiflood_on", val == "on")
        key2 = "enabled_set" if val == "on" else "disabled_set"
        await update.effective_message.reply_text(await tr(context, chat.id, key2, label=label))
        return
    cur = bool(await state.sget(context, chat.id, "antiflood_on", True))
    limit = int(await state.sget(context, chat.id, "flood_limit", 5))
    window = int(await state.sget(context, chat.id, "flood_time", 5))
    action = await state.sget(context, chat.id, "flood_action", "mute")
    act = await tr(context, chat.id, "act_" + action)
    await update.effective_message.reply_text(
        await tr(context, chat.id, "af_status",
                 v="ON" if cur else "OFF", l=str(limit), s=str(window), a=act),
        parse_mode="HTML",
    )


async def cmd_setflood(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(context, update.effective_chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    cid = update.effective_chat.id
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("/setflood 5")
        return
    n = max(3, min(int(context.args[0]), 50))
    await state.sset(context, cid, "flood_limit", n)
    await update.effective_message.reply_text(f"/setflood → {n}")


async def cmd_setfloodtime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(context, update.effective_chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    secs = parse_time(context.args[0]) if context.args else None
    if secs is None or secs < 1 or secs > 300:
        await update.effective_message.reply_text("/setfloodtime 5")
        return
    await state.sset(context, update.effective_chat.id, "flood_time", secs)
    await update.effective_message.reply_text(f"/setfloodtime → {secs}s")


async def cmd_setfloodaction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(context, update.effective_chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    cid = update.effective_chat.id
    val = context.args[0].lower() if context.args else ""
    if val not in ("mute", "kick", "ban"):
        await update.effective_message.reply_text("/setfloodaction mute|kick|ban")
        return
    await state.sset(context, cid, "flood_action", val)
    await update.effective_message.reply_text(
        f"/setfloodaction → {await tr(context, cid, 'act_' + val)}"
    )


async def cmd_antiraid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    val = context.args[0].lower() if context.args else ""
    label = await tr(context, chat.id, "lbl_antiraid")
    if val in ("on", "off"):
        await state.sset(context, chat.id, "antiraid_on", val == "on")
        key2 = "enabled_set" if val == "on" else "disabled_set"
        await update.effective_message.reply_text(await tr(context, chat.id, key2, label=label))
        return
    cur = bool(await state.sget(context, chat.id, "antiraid_on", True))
    mx = int(await state.sget(context, chat.id, "raid_max", 3))
    win = int(await state.sget(context, chat.id, "raid_window", 60))
    dur = int(await state.sget(context, chat.id, "raid_duration", 600))
    await update.effective_message.reply_text(
        await tr(context, chat.id, "ar_status",
                 v="ON" if cur else "OFF", n=str(mx), w=str(win), dur=fmt_duration(dur)),
        parse_mode="HTML",
    )


async def cmd_setraidmax(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(context, update.effective_chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    cid = update.effective_chat.id
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("/setraidmax 3")
        return
    n = max(2, min(int(context.args[0]), 100))
    await state.sset(context, cid, "raid_max", n)
    await update.effective_message.reply_text(f"/setraidmax → {n}")


async def cmd_setraidwindow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(context, update.effective_chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    secs = parse_time(context.args[0]) if context.args else None
    if secs is None or secs < 5 or secs > 3600:
        await update.effective_message.reply_text("/setraidwindow 60")
        return
    await state.sset(context, update.effective_chat.id, "raid_window", secs)
    await update.effective_message.reply_text(f"/setraidwindow → {secs}s")


async def cmd_setraidduration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(context, update.effective_chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    secs = parse_time(context.args[0]) if context.args else None
    if secs is None or secs < 60 or secs > 86400:
        await update.effective_message.reply_text("/setraidduration 10m")
        return
    await state.sset(context, update.effective_chat.id, "raid_duration", secs)
    await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "ua_on", dur=fmt_duration(secs)))


def register(app):
    app.add_handler(CommandHandler("antiflood", admin_only(cmd_antiflood)))
    app.add_handler(CommandHandler("setflood", admin_only(cmd_setflood)))
    app.add_handler(CommandHandler("setfloodtime", admin_only(cmd_setfloodtime)))
    app.add_handler(CommandHandler("setfloodaction", admin_only(cmd_setfloodaction)))
    app.add_handler(CommandHandler("antiraid", admin_only(cmd_antiraid)))
    app.add_handler(CommandHandler("setraidmax", admin_only(cmd_setraidmax)))
    app.add_handler(CommandHandler("setraidwindow", admin_only(cmd_setraidwindow)))
    app.add_handler(CommandHandler("setraidduration", admin_only(cmd_setraidduration)))
