import re
import unicodedata

from telegram import Update
from telegram.constants import ChatType, ParseMode
from telegram.error import TelegramError
from telegram.ext import CommandHandler, ContextTypes

from config import BLOCKLIST_LIMIT, FILTERS_LIMIT, NOTES_LIMIT
from guard import analytics, state
from guard.i18n import tr
from guard.permissions import admin_only
from guard.utils import (
    ban_user,
    delete_message,
    fill_template,
    is_user_admin,
    kick_user,
    log_event,
    mention,
    mute_user,
    name_of,
    parse_buttons,
    utcnow,
)
from datetime import timedelta

DEFAULT_BLOCKLIST = (
    "人民币",
    "包过验钞机",
    "拿货主页进群",
    "超市换现",
    "现金交易使用",
    "神仙频道",
    "带兄弟们一起挣钱",
    "还是免费的强烈推荐",
    "點關注打算跟",
    "点关注打算跟",
    "bobandod",
    "天天发免费策略",
    "天天發免費策略",
    "这样的博主哪里去找",
    "這樣的博主哪裡去找",
    "每周爽吃30倍",
    "每週爽吃30倍",
    "主流山寨都盤",
    "主流山寨都盘",
    "winbtcwin",
    "胜率这么高还天天发单",
    "勝率這麼高還天天發單",
    "给他宣传有福利",
    "給他宣傳有福利",
    "老登单子确实准",
    "老登單子确实准",
    "老登單子確實準",
    "btcupup",
    "每天发单，胜率还挺高",
    "每天發單，勝率還挺高",
    "又不收费，她的意义是什么",
    "又不收費，她的意義是什麼",
    "分享个福利频道给做合约的朋友",
    "分享個福利頻道給做合約的朋友",
    "多个指标多个参考",
    "多個指標多個參考",
    "最近偶然看到一个公开频道",
    "最近偶然看到一個公開頻道",
    "不如先多看看别人的交易思路",
    "不如先多看看別人的交易思路",
)
DEFAULT_BLOCKLIST_VERSION = 7


def _normalize_for_match(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return "".join(char for char in normalized if unicodedata.category(char) != "Cf")


def _clean_trigger(text: str | None) -> str | None:
    if not text:
        return None
    trigger = text.strip().splitlines()[0].strip()
    if not trigger or len(trigger) > 100:
        return None
    return _normalize_for_match(trigger)


async def _ensure_default_blocklist(context, chat_id: int) -> None:
    seeded = await state.sget(context, chat_id, "_default_blocklist_seeded", 0)
    try:
        seeded_version = int(seeded)
    except (TypeError, ValueError):
        seeded_version = 0
    if seeded_version >= DEFAULT_BLOCKLIST_VERSION:
        return
    db = context.bot_data["db"]
    for trigger in DEFAULT_BLOCKLIST:
        await db.execute(
            "INSERT OR IGNORE INTO blocklist(chat_id,trigger) VALUES(?,?)",
            (chat_id, trigger),
        )
    await state.sset(context, chat_id, "_default_blocklist_seeded", DEFAULT_BLOCKLIST_VERSION)


async def _get_content_from_reply_or_args(update: Update, context) -> str | None:
    msg = update.effective_message
    if msg.reply_to_message and (msg.reply_to_message.text or msg.reply_to_message.caption):
        return msg.reply_to_message.text or msg.reply_to_message.caption
    if context.args:
        return " ".join(context.args)
    return None


async def cmd_addblocklist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    await _ensure_default_blocklist(context, chat.id)
    db = context.bot_data["db"]
    n = await db.fetchone("SELECT COUNT(*) c FROM blocklist WHERE chat_id=?", (chat.id,))
    if n and n["c"] >= BLOCKLIST_LIMIT:
        await update.effective_message.reply_text(f"/addblocklist ⛔ {BLOCKLIST_LIMIT}")
        return
    trigger = _clean_trigger(" ".join(context.args))
    if not trigger and update.effective_message.reply_to_message:
        trigger = _clean_trigger(update.effective_message.reply_to_message.text)
    if not trigger:
        await update.effective_message.reply_text("/addblocklist <word>")
        return
    await db.execute("INSERT OR IGNORE INTO blocklist(chat_id,trigger) VALUES(?,?)", (chat.id, trigger))
    await update.effective_message.reply_text(
        await tr(context, chat.id, "bl_add", word=trigger)
    )


async def cmd_rmblocklist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    await _ensure_default_blocklist(context, chat.id)
    trigger = _clean_trigger(" ".join(context.args))
    if not trigger:
        await update.effective_message.reply_text("/rmblocklist <word>")
        return
    db = context.bot_data["db"]
    await db.execute("DELETE FROM blocklist WHERE chat_id=? AND trigger=?", (chat.id, trigger))
    await update.effective_message.reply_text(await tr(context, chat.id, "bl_rm", word=trigger))


async def cmd_blocklists(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _ensure_default_blocklist(context, update.effective_chat.id)
    db = context.bot_data["db"]
    rows = await db.fetchall("SELECT trigger FROM blocklist WHERE chat_id=? LIMIT 100", (update.effective_chat.id,))
    cid = update.effective_chat.id
    mode = await state.sget(context, cid, "blocklist_mode", "delete")
    if not rows:
        await update.effective_message.reply_text(await tr(context, cid, "bl_none", mode=mode))
        return
    triggers = ", ".join(r["trigger"] for r in rows)
    await update.effective_message.reply_text(
        await tr(context, cid, "bl_list", n=len(rows), mode=mode, words=triggers)
    )


async def cmd_blocklistmode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    val = context.args[0].lower() if context.args else ""
    if val not in ("delete", "warn", "mute", "kick", "ban"):
        cur = await state.sget(context, chat.id, "blocklist_mode", "delete")
        await update.effective_message.reply_text(await tr(context, chat.id, "bl_mode_cur", cur=cur))
        return
    await state.sset(context, chat.id, "blocklist_mode", val)
    await update.effective_message.reply_text(await tr(context, chat.id, "bl_mode_set", v=val))


async def check_blocklist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    msg = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    text = _normalize_for_match(msg.text or msg.caption or "")
    if not text:
        return False
    await _ensure_default_blocklist(context, chat.id)
    db = context.bot_data["db"]
    rows = await db.fetchall("SELECT trigger FROM blocklist WHERE chat_id=?", (chat.id,))
    compact_text = re.sub(r"\s+", "", text)
    hit = next(
        (
            r["trigger"]
            for r in rows
            if (normalized := _normalize_for_match(r["trigger"])) in text
            or re.sub(r"\s+", "", normalized) in compact_text
        ),
        None,
    )
    if not hit:
        return False
    mode = await state.sget(context, chat.id, "blocklist_mode", "delete")
    sender_chat = getattr(msg, "sender_chat", None)
    linked = getattr(chat, "linked_chat_id", None)
    untrusted_sender_chat = (
        sender_chat
        if sender_chat and sender_chat.id != chat.id and sender_chat.id != linked
        else None
    )
    if mode == "warn" and user is not None and untrusted_sender_chat is None:
        from guard.moderation import add_warn, clear_warns, get_warn_action, get_warn_limit

        count = await add_warn(context, chat.id, user.id, f"Blocked word: {hit}")
        limit = await get_warn_limit(context, chat.id)
        action = await get_warn_action(context, chat.id)
        note = f"⚠️ {count}/{limit}"
        if count >= limit and action != "none":
            if action == "ban":
                await ban_user(context, chat.id, user.id)
                note += " 🔨"
            elif action == "kick":
                await kick_user(context, chat.id, user.id)
                note += " 👢"
            elif action == "mute":
                await mute_user(context, chat.id, user.id, utcnow() + timedelta(hours=1))
                note += " 🔇 1h"
            await clear_warns(context, chat.id, user.id)
        try:
            warn_note = await context.bot.send_message(chat.id, note)
        except TelegramError:
            warn_note = None

        async def _del():
            import asyncio

            await asyncio.sleep(10)
            if warn_note:
                await delete_message(warn_note)

        context.application.create_task(_del())
    elif mode == "mute" and user is not None and untrusted_sender_chat is None:
        ok = await mute_user(context, chat.id, user.id, utcnow() + timedelta(minutes=30))
        if ok:
            try:
                await context.bot.send_message(chat.id, f"🔇 30m")
            except TelegramError:
                pass
        await analytics.event(context, chat.id, "mutes")
    elif mode == "kick" and user is not None and untrusted_sender_chat is None:
        await kick_user(context, chat.id, user.id)
        await analytics.event(context, chat.id, "kicks")
    elif mode == "ban":
        if untrusted_sender_chat is not None:
            try:
                await context.bot.ban_chat_sender_chat(chat.id, untrusted_sender_chat.id)
            except TelegramError:
                pass
            actor = f"Sender chat: <code>{untrusted_sender_chat.id}</code>"
        elif user is not None:
            await ban_user(context, chat.id, user.id)
            actor = f"User: <code>{user.id}</code>"
        else:
            actor = "User: unknown"
        await analytics.event(context, chat.id, "bans")
        await log_event(context, f"🚫 <b>Blocklist ban</b>\nChat: <code>{chat.id}</code>\n{actor}\nTrigger: {hit}")
    deleted = await delete_message(msg)
    return deleted


async def cmd_filter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == ChatType.PRIVATE:
        await update.effective_message.reply_text(await tr(context, chat.id, "use_grp"))
        return
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    if not context.args:
        await update.effective_message.reply_text("/filter <keyword> <text>")
        return
    keyword = context.args[0].lower()
    content = None
    if len(context.args) > 1:
        content = " ".join(context.args[1:])
    elif update.effective_message.reply_to_message:
        content = update.effective_message.reply_to_message.text or update.effective_message.reply_to_message.caption
    if not content:
        await update.effective_message.reply_text("/filter <keyword> <text>")
        return
    db = context.bot_data["db"]
    exists = await db.fetchone("SELECT 1 FROM filters WHERE chat_id=? AND keyword=?", (chat.id, keyword))
    n = await db.fetchone("SELECT COUNT(*) c FROM filters WHERE chat_id=?", (chat.id,))
    if n and n["c"] >= FILTERS_LIMIT and not exists:
        await update.effective_message.reply_text(f"/filter ⛔ {FILTERS_LIMIT}")
        return
    await db.execute(
        "INSERT INTO filters(chat_id,keyword,content) VALUES(?,?,?) "
        "ON CONFLICT(chat_id,keyword) DO UPDATE SET content=excluded.content",
        (chat.id, keyword, content),
    )
    key2 = "fl_upd" if exists else "fl_saved"
    await update.effective_message.reply_text(await tr(context, chat.id, key2, kw=keyword))


async def cmd_stop_filter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    if not context.args:
        await update.effective_message.reply_text("/stop <keyword>")
        return
    keyword = context.args[0].lower()
    db = context.bot_data["db"]
    await db.execute("DELETE FROM filters WHERE chat_id=? AND keyword=?", (chat.id, keyword))
    await update.effective_message.reply_text(await tr(context, chat.id, "fl_stopped", kw=keyword))


async def cmd_filters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = context.bot_data["db"]
    cid = update.effective_chat.id
    rows = await db.fetchall("SELECT keyword FROM filters WHERE chat_id=? LIMIT 200", (cid,))
    if not rows:
        await update.effective_message.reply_text(await tr(context, cid, "fl_none"))
        return
    kws = ", ".join(r["keyword"] for r in rows)
    await update.effective_message.reply_text(await tr(context, cid, "fl_list", kws=kws))


async def check_filters_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    text = (msg.text or "").strip()
    if not text:
        return
    db = context.bot_data["db"]
    lowered = text.lower()
    rows = await db.fetchall("SELECT keyword,content FROM filters WHERE chat_id=?", (chat.id,))
    for row in rows:
        kw = row["keyword"].lower()
        if kw in lowered.split() or lowered == kw:
            user = update.effective_user or msg.from_user
            rendered = await render_for(context, chat.id, row["content"], user)
            clean, kb = parse_buttons(rendered)
            try:
                await msg.reply_text(clean, parse_mode=ParseMode.HTML, reply_markup=kb)
            except TelegramError:
                pass
            return
    m = re.fullmatch(r"#(\w+)", lowered)
    if not m:
        return
    name = m.group(1)
    row = await db.fetchone("SELECT content FROM notes WHERE chat_id=? AND name=?", (chat.id, name))
    if row:
        user = update.effective_user or msg.from_user
        rendered = await render_for(context, chat.id, row["content"], user)
        clean, kb = parse_buttons(rendered)
        try:
            await msg.reply_text(clean, parse_mode=ParseMode.HTML, reply_markup=kb)
        except TelegramError:
            pass


async def render_for(context, chat_id: int, content: str, user) -> str:
    count = "?"
    title = "this chat"
    try:
        count = await context.bot.get_chat_member_count(chat_id)
    except TelegramError:
        pass
    try:
        chat = await context.bot.get_chat(chat_id)
        title = chat.title or title
    except TelegramError:
        pass
    fullname = name_of(user)
    return fill_template(
        content,
        first=user.first_name or "",
        last=user.last_name or "",
        fullname=fullname,
        username=f"@{user.username}" if user.username else fullname,
        id=user.id,
        chatname=title,
        count=count,
    )


async def cmd_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    if not context.args:
        await update.effective_message.reply_text("/save <name> <text>")
        return
    name = context.args[0].lstrip("#").lower()
    content = None
    if len(context.args) > 1:
        content = " ".join(context.args[1:])
    elif update.effective_message.reply_to_message:
        content = update.effective_message.reply_to_message.text or update.effective_message.reply_to_message.caption
    if not content:
        await update.effective_message.reply_text("/save <name> <text>")
        return
    db = context.bot_data["db"]
    n = await db.fetchone("SELECT COUNT(*) c FROM notes WHERE chat_id=?", (chat.id,))
    if n and n["c"] >= NOTES_LIMIT:
        await update.effective_message.reply_text(f"/save ⛔ {NOTES_LIMIT}")
        return
    await db.execute(
        "INSERT INTO notes(chat_id,name,content) VALUES(?,?,?) "
        "ON CONFLICT(chat_id,name) DO UPDATE SET content=excluded.content",
        (chat.id, name, content),
    )
    await update.effective_message.reply_text(await tr(context, chat.id, "note_saved", name=name))


async def cmd_clear_note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    if not context.args:
        await update.effective_message.reply_text("/clear <name>")
        return
    name = context.args[0].lstrip("#").lower()
    db = context.bot_data["db"]
    await db.execute("DELETE FROM notes WHERE chat_id=? AND name=?", (chat.id, name))
    await update.effective_message.reply_text(await tr(context, chat.id, "note_removed", name=name))


async def cmd_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = context.bot_data["db"]
    cid = update.effective_chat.id
    rows = await db.fetchall("SELECT name FROM notes WHERE chat_id=? LIMIT 200", (cid,))
    if not rows:
        await update.effective_message.reply_text(await tr(context, cid, "notes_none"))
        return
    names = " ".join("#" + r["name"] for r in rows)
    await update.effective_message.reply_text(await tr(context, cid, "notes_list", names=names))


async def cmd_get_note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: /get <notename>")
        return
    name = context.args[0].lstrip("#").lower()
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT content FROM notes WHERE chat_id=? AND name=?", (update.effective_chat.id, name))
    if not row:
        await update.effective_message.reply_text("/get <name>")
        return
    rendered = await render_for(context, update.effective_chat.id, row["content"], update.effective_user)
    clean, kb = parse_buttons(rendered)
    await update.effective_message.reply_text(clean, parse_mode=ParseMode.HTML, reply_markup=kb)


def register(app):
    app.add_handler(CommandHandler("addblocklist", admin_only(cmd_addblocklist)))
    app.add_handler(CommandHandler("rmblocklist", admin_only(cmd_rmblocklist)))
    app.add_handler(CommandHandler(["blocklists", "blocklist"], cmd_blocklists))
    app.add_handler(CommandHandler("blocklistmode", admin_only(cmd_blocklistmode)))
    app.add_handler(CommandHandler("filter", admin_only(cmd_filter)))
    app.add_handler(CommandHandler("stop", admin_only(cmd_stop_filter)))
    app.add_handler(CommandHandler(["filters", "filterlist"], cmd_filters))
    app.add_handler(CommandHandler("save", admin_only(cmd_save)))
    app.add_handler(CommandHandler("clear", admin_only(cmd_clear_note)))
    app.add_handler(CommandHandler("notes", cmd_notes))
    app.add_handler(CommandHandler("get", cmd_get_note))
