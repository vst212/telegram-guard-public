import json
from datetime import timedelta

from telegram import Update
from telegram.constants import ChatType, ParseMode
from telegram.error import TelegramError
from telegram.ext import CommandHandler, ContextTypes
from telegram.helpers import mention_html

from guard import analytics, state
from guard.i18n import tr
from guard.permissions import admin_only
from guard.utils import (
    ban_user,
    bot_can,
    extract_target,
    fmt_duration,
    is_user_admin,
    is_sender_chat_admin,
    kick_user,
    log_event,
    mute_user,
    name_of,
    parse_time,
    unmute_user,
    utcnow,
)

DEFAULT_WARN_LIMIT = 3


async def _admin(update: Update, context) -> bool:
    chat = update.effective_chat
    if await is_sender_chat_admin(update, context):
        return True
    return await is_user_admin(context, chat.id, update.effective_user.id)


async def _target_of(update: Update, context):
    user, rest = extract_target(update, context.args)
    if user is None:
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "target_needed")
        )
    return user, rest


def stub_name(user) -> str:
    return name_of(user)


async def get_warn_limit(context, chat_id: int) -> int:
    return int(await state.sget(context, chat_id, "warn_limit", DEFAULT_WARN_LIMIT))


async def get_warn_action(context, chat_id: int) -> str:
    return str(await state.sget(context, chat_id, "warn_action", "ban"))


async def add_warn(context, chat_id: int, user_id: int, reason: str) -> int:
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT count,reasons FROM warns WHERE chat_id=? AND user_id=?", (chat_id, user_id))
    count = (row["count"] if row else 0) + 1
    reasons = json.loads(row["reasons"]) if row and row["reasons"] else []
    reasons.append(reason)
    await db.execute(
        "INSERT INTO warns(chat_id,user_id,count,reasons) VALUES(?,?,?,?) "
        "ON CONFLICT(chat_id,user_id) DO UPDATE SET count=excluded.count, reasons=excluded.reasons",
        (chat_id, user_id, count, json.dumps(reasons)),
    )
    return count


async def clear_warns(context, chat_id: int, user_id: int):
    db = context.bot_data["db"]
    await db.execute("DELETE FROM warns WHERE chat_id=? AND user_id=?", (chat_id, user_id))


async def cmd_warn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    if not await _admin(update, context):
        await msg.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    target, rest = await _target_of(update, context)
    if target is None:
        return
    if await is_user_admin(context, chat.id, target.id):
        await msg.reply_text(await tr(context, chat.id, "cant_mod_admins"))
        return
    reason = " ".join(rest).strip() or "No reason given"
    count = await add_warn(context, chat.id, target.id, reason)
    limit = await get_warn_limit(context, chat.id)
    action = await get_warn_action(context, chat.id)
    name = mention_html(target.id, stub_name(target))
    text = await tr(context, chat.id, "warned", name=name, count=count, limit=limit, reason=reason)
    if count >= limit:
        acted = action
        if action == "ban":
            ok = await ban_user(context, chat.id, target.id)
            extra_key = "x_banned"
        elif action == "kick":
            ok = await kick_user(context, chat.id, target.id)
            extra_key = "x_kicked"
        elif action == "mute":
            until = utcnow() + timedelta(hours=1)
            ok = await mute_user(context, chat.id, target.id, until)
            extra_key = "x_muted"
        else:
            acted = None
            extra_key = None
        await clear_warns(context, chat.id, target.id)
        if acted:
            if extra_key == "x_muted":
                extra = await tr(context, chat.id, "x_muted", dur=fmt_duration(3600))
            elif extra_key:
                extra = await tr(context, chat.id, extra_key)
            else:
                extra = await tr(context, chat.id, "x_none")
            text += await tr(context, chat.id, "lim_head", extra=extra)
            await analytics.event(context, chat.id, action if action != "none" else "warn")
            await log_event(
                context,
                f"⚠️ <b>Warn-limit {action}</b>\nChat: <code>{chat.id}</code>\nUser: <code>{target.id}</code>\nReason: {reason}",
            )
        else:
            await analytics.event(context, chat.id, "warns")
    else:
        await analytics.event(context, chat.id, "warns")
    await msg.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_dwarn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if msg.reply_to_message:
        await msg.reply_to_message.delete()
    await cmd_warn(update, context)


async def cmd_warns(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    target, _ = await _target_of(update, context)
    if target is None:
        return
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT count,reasons FROM warns WHERE chat_id=? AND user_id=?", (chat.id, target.id))
    limit = await get_warn_limit(context, chat.id)
    if not row or row["count"] == 0:
        await update.effective_message.reply_text(
            await tr(context, chat.id, "warn_none", name=mention_html(target.id, stub_name(target))),
            parse_mode=ParseMode.HTML,
        )
        return
    reasons = json.loads(row["reasons"]) if row["reasons"] else []
    lines = [f"{i}. {r}" for i, r in enumerate(reasons, 1)]
    head = await tr(
        context, chat.id, "warn_head",
        name=mention_html(target.id, stub_name(target)), count=row["count"], limit=limit,
    )
    await update.effective_message.reply_text(head + "\n" + "\n".join(lines), parse_mode=ParseMode.HTML)


async def cmd_resetwarns(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    target, _ = await _target_of(update, context)
    if target is None:
        return
    await clear_warns(context, update.effective_chat.id, target.id)
    await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "warn_reset"))


async def cmd_warnlimit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    cid = update.effective_chat.id
    if not context.args or not context.args[0].isdigit():
        cur = await get_warn_limit(context, cid)
        await update.effective_message.reply_text(f"{cur} • Usage: /warnlimit 3")
        return
    n = max(1, min(int(context.args[0]), 100))
    await state.sset(context, cid, "warn_limit", n)
    await update.effective_message.reply_text(f"/warnlimit → {n}")


async def cmd_warnaction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    if not context.args or context.args[0].lower() not in ("ban", "kick", "mute", "none"):
        cur = await get_warn_action(context, update.effective_chat.id)
        await update.effective_message.reply_text(f"{cur} • Usage: /warnaction ban|kick|mute|none")
        return
    val = context.args[0].lower()
    await state.sset(context, update.effective_chat.id, "warn_action", val)
    await update.effective_message.reply_text(f"Users hitting the warn limit will now be {val}ned/acted on: {val}.")


async def cmd_mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _do_mute(update, context, permanent=True)


async def cmd_tmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _do_mute(update, context, permanent=False)


async def _do_mute(update: Update, context, permanent: bool):
    msg = update.effective_message
    chat = update.effective_chat
    if not await _admin(update, context):
        await msg.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    target, rest = await _target_of(update, context)
    if target is None:
        return
    if await is_user_admin(context, chat.id, target.id):
        await msg.reply_text(await tr(context, chat.id, "cant_mod_admins"))
        return
    if not await bot_can(context, chat.id, "can_restrict_members"):
        await msg.reply_text(await tr(context, chat.id, "need_restrict"))
        return
    secs = parse_time(rest[0]) if rest else None
    until = None
    dur_txt = "forever"
    if not permanent:
        if secs is None:
            await msg.reply_text(await tr(context, chat.id, "tmute_u"))
            return
        until = utcnow() + timedelta(seconds=secs)
        dur_txt = fmt_duration(secs)
    elif secs:
        until = utcnow() + timedelta(seconds=secs)
        dur_txt = fmt_duration(secs)
    ok = await mute_user(context, chat.id, target.id, until)
    if ok:
        await msg.reply_text(
            await tr(context, chat.id, "muted", name=mention_html(target.id, stub_name(target)), dur=dur_txt),
            parse_mode=ParseMode.HTML,
        )
        await analytics.event(context, chat.id, "mutes")
        await log_event(
            context,
            f"🔇 <b>Mute ({dur_txt})</b>\nChat: <code>{chat.id}</code>\nUser: <code>{target.id}</code>\nBy: {update.effective_user.id}",
        )
    else:
        await msg.reply_text(await tr(context, chat.id, "mute_fail"))


async def cmd_unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    target, _ = await _target_of(update, context)
    if target is None:
        return
    ok = await unmute_user(context, chat.id, target.id)
    key2 = "unmuted" if ok else "unmute_fail"
    await update.effective_message.reply_text(await tr(context, chat.id, key2))


async def cmd_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _do_ban(update, context, temporary=False)


async def cmd_tban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _do_ban(update, context, temporary=True)


async def _do_ban(update: Update, context, temporary: bool):
    msg = update.effective_message
    chat = update.effective_chat
    if not await _admin(update, context):
        await msg.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    target, rest = await _target_of(update, context)
    if target is None:
        return
    if target.id == context.bot.id:
        await msg.reply_text(await tr(context, chat.id, "no_self_ban"))
        return
    if await is_user_admin(context, chat.id, target.id):
        await msg.reply_text(await tr(context, chat.id, "cant_mod_admins"))
        return
    if not await bot_can(context, chat.id, "can_restrict_members"):
        await msg.reply_text(await tr(context, chat.id, "need_restrict"))
        return
    until = None
    dur_txt = "🛡 ∞"
    if temporary:
        secs = parse_time(rest[0]) if rest else None
        if secs is None:
            await msg.reply_text(await tr(context, chat.id, "tban_u"))
            return
        until = utcnow() + timedelta(seconds=secs)
        dur_txt = fmt_duration(secs)
        rest = rest[1:]
    reason = " ".join(rest).strip() or "No reason given"
    ok = await ban_user(context, chat.id, target.id, until)
    if ok:
        await msg.reply_text(
            await tr(
                context, chat.id, "banned",
                name=mention_html(target.id, stub_name(target)), dur=dur_txt, reason=reason,
            ),
            parse_mode=ParseMode.HTML,
        )
        await analytics.event(context, chat.id, "bans")
        await log_event(
            context,
            f"🔨 <b>Ban ({dur_txt})</b>\nChat: <code>{chat.id}</code>\nUser: <code>{target.id}</code>\nBy: {update.effective_user.id}\nReason: {reason}",
        )
    else:
        await msg.reply_text(await tr(context, chat.id, "ban_fail"))


async def cmd_unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    target, _ = await _target_of(update, context)
    if target is None:
        return
    try:
        await context.bot.unban_chat_member(chat.id, target.id, only_if_banned=True)
        await update.effective_message.reply_text(await tr(context, chat.id, "unbanned"))
    except TelegramError:
        await update.effective_message.reply_text(await tr(context, chat.id, "unban_fail"))


async def cmd_kick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    if not await _admin(update, context):
        await msg.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    target, _ = await _target_of(update, context)
    if target is None:
        return
    if await is_user_admin(context, chat.id, target.id):
        await msg.reply_text(await tr(context, chat.id, "cant_mod_admins"))
        return
    ok = await kick_user(context, chat.id, target.id)
    if ok:
        await msg.reply_text(
            await tr(context, chat.id, "kicked", name=mention_html(target.id, stub_name(target))),
            parse_mode=ParseMode.HTML,
        )
        await analytics.event(context, chat.id, "kicks")
    else:
        await msg.reply_text(await tr(context, chat.id, "kick_fail"))


async def cmd_pin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    if not await _admin(update, context):
        await msg.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    target_msg = msg.reply_to_message
    if not target_msg:
        await msg.reply_text(await tr(context, chat.id, "pin_u"))
        return
    silent = bool(context.args and context.args[0].lower() in ("silent", "quiet"))
    try:
        await target_msg.pin(disable_notification=silent)
        await msg.reply_text(await tr(context, chat.id, "pinned"))
    except TelegramError:
        await msg.reply_text(await tr(context, chat.id, "pin_fail"))


async def cmd_unpin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    try:
        await update.effective_chat.unpin_all_messages()
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "unpin_all"))
    except TelegramError:
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "unpin_fail"))


async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    if chat.type == ChatType.PRIVATE:
        return
    enabled = bool(await state.sget(context, chat.id, "reports_on", True))
    if not enabled:
        return
    target_msg = msg.reply_to_message
    if not target_msg or not target_msg.from_user:
        await msg.reply_text(await tr(context, chat.id, "rep_none"))
        return
    try:
        admins = await context.bot.get_chat_administrators(chat.id)
    except TelegramError:
        return
    mentions = " ".join(a.user.mention_html() for a in admins if not a.user.is_bot)
    link = target_msg.link
    reporter = msg.from_user.mention_html()
    text = await tr(context, chat.id, "rep_head", name=reporter)
    if link:
        view = await tr(context, chat.id, "view_msg")
        text += f'\n<a href="{link}">{view}</a>'
    await msg.reply_text(f"{text}\n{mentions}", parse_mode=ParseMode.HTML, disable_web_page_preview=True)


async def cmd_reports_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    cid = update.effective_chat.id
    val = (context.args[0].lower() if context.args else "")
    if val not in ("on", "off"):
        cur = bool(await state.sget(context, cid, "reports_on", True))
        await update.effective_message.reply_text(
            await tr(context, cid, "status_is",
                     label=await tr(context, cid, "lbl_reports"), v="on" if cur else "off",
                     cmd="/reports on|off"),
            parse_mode=ParseMode.HTML,
        )
        return
    await state.sset(context, cid, "reports_on", val == "on")
    key2 = "enabled_set" if val == "on" else "disabled_set"
    await update.effective_message.reply_text(
        await tr(context, cid, key2, label=await tr(context, cid, "lbl_reports"))
    )


async def cmd_approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    target, _ = await _target_of(update, context)
    if target is None:
        return
    db = context.bot_data["db"]
    await db.execute("INSERT OR IGNORE INTO approvals(chat_id,user_id) VALUES(?,?)", (chat.id, target.id))
    from guard import state as st

    st.bust_approval(context, chat.id, target.id)
    await update.effective_message.reply_text(
        await tr(context, chat.id, "appr_ok", name=mention_html(target.id, stub_name(target))),
        parse_mode=ParseMode.HTML,
    )


async def cmd_disapprove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await _admin(update, context):
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "admins_only")
        )
        return
    target, _ = await _target_of(update, context)
    if target is None:
        return
    db = context.bot_data["db"]
    await db.execute("DELETE FROM approvals WHERE chat_id=? AND user_id=?", (chat.id, target.id))
    from guard import state as st

    st.bust_approval(context, chat.id, target.id)
    await update.effective_message.reply_text(await tr(context, chat.id, "appr_off"))


async def cmd_approvals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = context.bot_data["db"]
    rows = await db.fetchall("SELECT user_id FROM approvals WHERE chat_id=? LIMIT 50", (update.effective_chat.id,))
    if not rows:
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "appr_none"))
        return
    lines = [f"• <code>{r['user_id']}</code>" for r in rows]
    await update.effective_message.reply_text("<b>Approved users:</b>\n" + "\n".join(lines), parse_mode=ParseMode.HTML)


def register(app):
    app.add_handler(CommandHandler("warn", admin_only(cmd_warn)))
    app.add_handler(CommandHandler("dwarn", admin_only(cmd_dwarn)))
    app.add_handler(CommandHandler("warns", cmd_warns))
    app.add_handler(CommandHandler("resetwarns", admin_only(cmd_resetwarns)))
    app.add_handler(CommandHandler("warnlimit", admin_only(cmd_warnlimit)))
    app.add_handler(CommandHandler("warnaction", admin_only(cmd_warnaction)))
    app.add_handler(CommandHandler("mute", admin_only(cmd_mute)))
    app.add_handler(CommandHandler("tmute", admin_only(cmd_tmute)))
    app.add_handler(CommandHandler("unmute", admin_only(cmd_unmute)))
    app.add_handler(CommandHandler("ban", admin_only(cmd_ban)))
    app.add_handler(CommandHandler("tban", admin_only(cmd_tban)))
    app.add_handler(CommandHandler("unban", admin_only(cmd_unban)))
    app.add_handler(CommandHandler("kick", admin_only(cmd_kick)))
    app.add_handler(CommandHandler("pin", admin_only(cmd_pin)))
    app.add_handler(CommandHandler("unpin", admin_only(cmd_unpin)))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(CommandHandler("admins", cmd_report))
    app.add_handler(CommandHandler("reports", admin_only(cmd_reports_toggle)))
    app.add_handler(CommandHandler("approve", admin_only(cmd_approve)))
    app.add_handler(CommandHandler("disapprove", admin_only(cmd_disapprove)))
    app.add_handler(CommandHandler("approvals", cmd_approvals))
