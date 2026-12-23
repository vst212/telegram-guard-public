import html
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatMemberStatus, ChatType, ParseMode
from telegram.error import TelegramError
from telegram.ext import ChatMemberHandler, CommandHandler, ContextTypes

from guard import state
from guard.cas import cas_url, is_cas_banned
from guard.i18n import HELP_FULL_EN, HELP_SHORT, get_lang, tr
from guard.permissions import admin_only
from guard.utils import extract_target, is_user_admin, name_of


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    kb = None
    if context.bot.username:
        kb = InlineKeyboardMarkup(
            [[
                InlineKeyboardButton(
                    await tr(context, chat.id, "btn_add_group", user=update.effective_user),
                    url=f"https://t.me/{context.bot.username}?startgroup=true",
                )
            ]]
        )
    await update.effective_message.reply_text(
        await tr(context, chat.id, "start_txt", user=update.effective_user),
        reply_markup=kb,
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    lang = await get_lang(context, chat.id, update.effective_user)
    text = HELP_SHORT.get(lang) or HELP_SHORT["en"]
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, disable_web_page_preview=True)


async def cmd_helpall(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        HELP_FULL_EN, parse_mode=ParseMode.HTML, disable_web_page_preview=True
    )


async def cmd_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    msg = update.effective_message
    cid = chat.id
    line1 = await tr(context, cid, "id_chat")
    text = f"{line1} <code>{chat.id}</code>"
    if msg.reply_to_message and msg.reply_to_message.from_user:
        line2 = await tr(context, cid, "id_user")
        text += f"\n{line2} <code>{msg.reply_to_message.from_user.id}</code>"
    elif update.effective_user:
        line3 = await tr(context, cid, "id_you")
        text += f"\n{line3} <code>{update.effective_user.id}</code>"
    await msg.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t0 = time.perf_counter()
    sent = await update.effective_message.reply_text("...")
    ms = (time.perf_counter() - t0) * 1000
    try:
        await sent.edit_text(f"🏓 {ms:.0f}ms")
    except Exception:
        pass


async def cmd_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    cid = chat.id
    target, _ = extract_target(update, context.args)
    if target is None:
        target = update.effective_user
    db = context.bot_data["db"]
    warn_row = await db.fetchone("SELECT count FROM warns WHERE chat_id=? AND user_id=?", (cid, target.id))
    approved = await state.is_approved(context, cid, target.id) if chat.type != "private" else False
    cas = await is_cas_banned(target.id)
    from guard.federation import get_chat_fed, fed_banned as fed_banned_check

    fed = await get_chat_fed(context, cid) if chat.type != "private" else None
    fbanned = await fed_banned_check(context, cid, target.id) if fed else False

    cas_txt = await tr(context, cid, "info_cas_ban") if cas else await tr(context, cid, "info_cas_clean")
    appr_txt = await tr(context, cid, "info_appr_yes") if approved else await tr(context, cid, "info_appr_no")
    warns_l = await tr(context, cid, "info_warns")
    lines = [
        f"👤 <b>{html.escape(name_of(target))}</b>",
        f"ID: <code>{target.id}</code>",
        f"Username: @{target.username}" if getattr(target, "username", None) else "",
        f"CAS: {cas_txt} ({cas_url(target.id)})",
    ]
    if chat.type != "private":
        lines.append(f"{warns_l} {warn_row['count'] if warn_row else 0}")
        lines.append(f"{appr_l := '⭐'}: {appr_txt}")
        if fed:
            fed_txt = await tr(context, cid, "info_fed_ban") if fbanned else await tr(context, cid, "info_fed_ok")
            lines.append(f"⛓ {fed['name']}: {fed_txt}")
    lines = [ln for ln in lines if ln]
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML, disable_web_page_preview=True)


async def cmd_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text(await tr(context, chat.id, "use_grp"))
        return
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    vals = {}
    keys = [
        ("captcha_mode", "math"),
        ("captcha_timeout", 180),
        ("captcha_kick", True),
        ("captcha_strict", True),
        ("min_age_hours", 0),
        ("antiflood_on", True),
        ("flood_limit", 5),
        ("flood_time", 5),
        ("flood_action", "mute"),
        ("antiraid_on", True),
        ("raid_max", 3),
        ("raid_window", 60),
        ("cas_enabled", True),
        ("warn_limit", 3),
        ("warn_action", "ban"),
        ("reports_on", True),
        ("blocklist_mode", "delete"),
        ("welcome_on", True),
        ("goodbye_on", True),
        ("clean_service", False),
        ("del_cmds", False),
    ]
    for key, default in keys:
        vals[key] = await state.sget(context, chat.id, key, default)
    locks = await state.sget(context, chat.id, "locks", [])
    ua_until = float(await state.sget(context, chat.id, "ua_until", 0))
    under_attack = "ON 🛡" if time.time() < ua_until else "off"
    fed = None
    if await state.sget(context, chat.id, "federation", None):
        from guard.federation import get_chat_fed

        fed_obj = await get_chat_fed(context, chat.id)
        fed = fed_obj["name"] if fed_obj else "?"
    body = "\n".join(f"• {k}: <code>{v}</code>" for k, v in vals.items())
    text = (
        f"⚙️ <b>Settings</b> — {html.escape(chat.title or 'this chat')}\n\n"
        f"{body}\n"
        f"• locks: <code>{', '.join(locks) if locks else '—'}</code>\n"
        f"• under_attack: {under_attack}\n"
        f"• federation: <code>{fed or '—'}</code>\n\n"
        "/help • /lang"
    )
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)


async def on_my_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Greet admins when the bot is added to or promoted in a group."""
    cm = update.my_chat_member
    if cm is None or cm.chat is None:
        return
    chat = cm.chat
    if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return
    me = context.bot.id
    if cm.new_chat_member.user.id != me:
        return
    old = cm.old_chat_member.status
    new = cm.new_chat_member.status
    was_out = old in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED)
    is_in = new in (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.RESTRICTED)
    try:
        if was_out and is_in:
            await context.bot.send_message(
                chat.id,
                await tr(context, chat.id, "group_added"),
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        elif old == ChatMemberStatus.MEMBER and new == ChatMemberStatus.ADMINISTRATOR:
            await context.bot.send_message(
                chat.id,
                await tr(context, chat.id, "group_ready"),
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
    except TelegramError:
        pass


def register(app):
    app.add_handler(CommandHandler(["start"], cmd_start))
    app.add_handler(CommandHandler(["help"], cmd_help))
    app.add_handler(CommandHandler("helpall", cmd_helpall))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("ping", cmd_ping))
    app.add_handler(CommandHandler(["info", "whois"], cmd_info))
    app.add_handler(CommandHandler("settings", admin_only(cmd_settings)))
    app.add_handler(ChatMemberHandler(on_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
