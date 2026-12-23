from telegram import Update
from telegram.constants import ChatType, ParseMode
from telegram.error import TelegramError
from telegram.ext import CommandHandler, ContextTypes

from guard import state
from guard.i18n import default_goodbye, default_welcome, get_lang, tr
from guard.utils import fill_template, is_user_admin, name_of, parse_buttons

DEFAULT_WELCOME_EN = (
    "👋 Hey {fullname}, welcome to <b>{chatname}</b>!\n"
    "You are member #{count}. Enjoy your stay!"
)


async def welcome_default(context, chat_id: int, user) -> str:
    lang = await get_lang(context, chat_id, user)
    return default_welcome(lang)
DEFAULT_GOODBYE_EN = "😢 <b>{fullname}</b> has left {chatname}. Bye!"


async def goodbye_default(context, chat_id: int, user) -> str:
    lang = await get_lang(context, chat_id, user)
    return default_goodbye(lang)


async def _chat_values(context, chat_id: int) -> dict:
    chat_name = "this chat"
    count = "?"
    try:
        chat = await context.bot.get_chat(chat_id)
        chat_name = chat.title or chat_name
    except TelegramError:
        pass
    try:
        count = await context.bot.get_chat_member_count(chat_id)
    except TelegramError:
        pass
    return {"chatname": chat_name, "count": count}


async def render(context, chat_id: int, text: str, user) -> str:
    vals = await _chat_values(context, chat_id)
    fullname = name_of(user)
    values = {
        **vals,
        "first": user.first_name or "",
        "last": user.last_name or "",
        "fullname": fullname,
        "username": f"@{user.username}" if user.username else fullname,
        "id": user.id,
    }
    return fill_template(text, **values)


async def send_welcome(context, chat_id: int, user, after_captcha: bool = False) -> None:
    if user is None or user.is_bot:
        return
    enabled = bool(await state.sget(context, chat_id, "welcome_on", True))
    if not enabled:
        return
    text_tpl = await state.sget(context, chat_id, "welcome_text", None)
    if not text_tpl:
        text_tpl = await welcome_default(context, chat_id, user)
    rendered = await render(context, chat_id, text_tpl, user)
    clean_text, kb = parse_buttons(rendered)
    try:
        sent = await context.bot.send_message(chat_id, clean_text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except TelegramError:
        return
    if bool(await state.sget(context, chat_id, "clean_welcome", False)):
        prev = await state.sget(context, chat_id, "last_welcome_msg", 0)
        if prev:
            try:
                await context.bot.delete_message(chat_id, int(prev))
            except (TelegramError, ValueError):
                pass
        await state.sset(context, chat_id, "last_welcome_msg", sent.message_id)


async def send_goodbye(context, chat_id: int, user) -> None:
    if user is None or user.is_bot:
        return
    enabled = bool(await state.sget(context, chat_id, "goodbye_on", True))
    if not enabled:
        return
    text_tpl = await state.sget(context, chat_id, "goodbye_text", None)
    if not text_tpl:
        text_tpl = await goodbye_default(context, chat_id, user)
    rendered = await render(context, chat_id, text_tpl, user)
    clean_text, kb = parse_buttons(rendered)
    try:
        await context.bot.send_message(chat_id, clean_text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except TelegramError:
        pass


def _is_onoff(args) -> bool | None:
    if not args:
        return None
    val = args[0].strip().lower()
    if val in ("on", "yes", "true", "1"):
        return True
    if val in ("off", "no", "false", "0"):
        return False
    return None


def _admin_only(func):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        if chat.type == ChatType.PRIVATE:
            await update.effective_message.reply_text(await tr(context, chat.id, "use_grp"))
            return
        if not await is_user_admin(context, chat.id, update.effective_user.id):
            await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
            return
        await func(update, context)

    return wrapper


@_admin_only
async def cmd_setwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    new_text = None
    if msg.reply_to_message and msg.reply_to_message.text:
        new_text = msg.reply_to_message.text
    elif context.args:
        new_text = " ".join(context.args)
    if not new_text:
        await msg.reply_text("/setwelcome <text>")
        return
    await state.sset(context, update.effective_chat.id, "welcome_text", new_text)
    await msg.reply_text(await tr(context, update.effective_chat.id, "wl_saved"))


@_admin_only
async def cmd_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    toggle = _is_onoff(context.args)
    cid = update.effective_chat.id
    label = "/welcome"
    if toggle is None:
        enabled = bool(await state.sget(context, cid, "welcome_on", True))
        tpl = await state.sget(context, cid, "welcome_text", None) or await welcome_default(
            context, cid, update.effective_user
        )
        await update.effective_message.reply_text(
            f"{label}: <b>{'on' if enabled else 'off'}</b>\n---\n{tpl}",
            parse_mode=ParseMode.HTML,
        )
        return
    await state.sset(context, cid, "welcome_on", toggle)
    key2 = "enabled_set" if toggle else "disabled_set"
    await update.effective_message.reply_text(await tr(context, cid, key2, label=label))


@_admin_only
async def cmd_resetwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await state.sdel(context, update.effective_chat.id, "welcome_text")
    await update.effective_message.reply_text("♻ /setwelcome")


@_admin_only
async def cmd_setgoodbye(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    new_text = None
    if msg.reply_to_message and msg.reply_to_message.text:
        new_text = msg.reply_to_message.text
    elif context.args:
        new_text = " ".join(context.args)
    if not new_text:
        await msg.reply_text("/setgoodbye <text>")
        return
    await state.sset(context, update.effective_chat.id, "goodbye_text", new_text)
    await msg.reply_text(await tr(context, update.effective_chat.id, "gb_saved"))


@_admin_only
async def cmd_goodbye(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    toggle = _is_onoff(context.args)
    label = "/goodbye"
    if toggle is None:
        enabled = bool(await state.sget(context, chat_id, "goodbye_on", True))
        await update.effective_message.reply_text(
            f"{label}: <b>{'on' if enabled else 'off'}</b>", parse_mode=ParseMode.HTML
        )
        return
    await state.sset(context, chat_id, "goodbye_on", toggle)
    key2 = "enabled_set" if toggle else "disabled_set"
    await update.effective_message.reply_text(await tr(context, chat_id, key2, label=label))


@_admin_only
async def cmd_resetgoodbye(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await state.sdel(context, update.effective_chat.id, "goodbye_text")
    await update.effective_message.reply_text("♻ /setgoodbye")


async def cmd_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if update.effective_chat.type == ChatType.PRIVATE:
        await update.effective_message.reply_text("Use /rules in a group.")
        return
    rules = await state.sget(context, chat_id, "rules_text", "")
    if not rules:
        await update.effective_message.reply_text(await tr(context, chat_id, "rules_none"))
        return
    clean, kb = parse_buttons(rules)
    try:
        await update.effective_message.delete()
    except TelegramError:
        pass
    await update.effective_chat.send_message(clean, parse_mode=ParseMode.HTML, reply_markup=kb)


@_admin_only
async def cmd_setrules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    new_text = None
    if msg.reply_to_message and msg.reply_to_message.text:
        new_text = msg.reply_to_message.text
    elif context.args:
        new_text = " ".join(context.args)
    if not new_text:
        await msg.reply_text("/setrules <text>")
        return
    await state.sset(context, update.effective_chat.id, "rules_text", new_text)
    await msg.reply_text(await tr(context, update.effective_chat.id, "rules_saved"))


@_admin_only
async def cmd_clearrules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await state.sdel(context, update.effective_chat.id, "rules_text")
    await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "rules_cleared"))


async def _generic_toggle(update: Update, context, key: str, label_key: str, default: bool):
    chat_id = update.effective_chat.id
    label = await tr(context, chat_id, label_key)
    toggle = _is_onoff(context.args)
    if toggle is None:
        cur = bool(await state.sget(context, chat_id, key, default))
        v = "ON" if cur else "OFF"
        await update.effective_message.reply_text(
            f"{label}: <b>{v}</b> (on|off)", parse_mode=ParseMode.HTML
        )
        return
    await state.sset(context, chat_id, key, toggle)
    key2 = "enabled_set" if toggle else "disabled_set"
    await update.effective_message.reply_text(await tr(context, chat_id, key2, label=label))


@_admin_only
async def cmd_cleanservice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _generic_toggle(update, context, "clean_service", "lbl_service", False)


@_admin_only
async def cmd_cleanwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _generic_toggle(update, context, "clean_welcome", "lbl_clnwl", False)


@_admin_only
async def cmd_delcmds(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _generic_toggle(update, context, "del_cmds", "lbl_delcmds", False)


async def maybe_delete_service(msg) -> bool:
    kinds = ("new_chat_members", "left_chat_member")
    return any(getattr(msg, k, None) for k in kinds)


def register(app):
    app.add_handler(CommandHandler("setwelcome", cmd_setwelcome))
    app.add_handler(CommandHandler("welcome", cmd_welcome))
    app.add_handler(CommandHandler("resetwelcome", cmd_resetwelcome))
    app.add_handler(CommandHandler("setgoodbye", cmd_setgoodbye))
    app.add_handler(CommandHandler("goodbye", cmd_goodbye))
    app.add_handler(CommandHandler("resetgoodbye", cmd_resetgoodbye))
    app.add_handler(CommandHandler("rules", cmd_rules))
    app.add_handler(CommandHandler("setrules", cmd_setrules))
    app.add_handler(CommandHandler("clearrules", cmd_clearrules))
    app.add_handler(CommandHandler("cleanservice", cmd_cleanservice))
    app.add_handler(CommandHandler("cleanwelcome", cmd_cleanwelcome))
    app.add_handler(CommandHandler("delcmds", cmd_delcmds))
