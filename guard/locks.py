import asyncio
import re

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import CommandHandler, ContextTypes, MessageHandler, filters

from guard import state
from guard.i18n import tr
from guard.permissions import admin_only
from guard.utils import bot_can, delete_message, is_user_admin, log_event, mention, name_of

LOCK_TYPES = [
    "urls",
    "invitelinks",
    "forwards",
    "stickers",
    "gifs",
    "videos",
    "videonotes",
    "photos",
    "documents",
    "audio",
    "voice",
    "media",
    "commands",
    "anonchannel",
    "all",
]

MEDIA_TYPES = {"photos", "videos", "gifs", "stickers", "audio", "voice", "videonotes", "documents"}

INVITE_RE = re.compile(r"(t\.me/joinchat/|t\.me/\+|telegram\.me/joinchat/)", re.IGNORECASE)


async def get_locks(context, chat_id: int) -> set:
    val = await state.sget(context, chat_id, "locks", [])
    return set(val or [])


async def set_lock(context, chat_id: int, lock: str, enabled: bool):
    cur = await get_locks(context, chat_id)
    if enabled:
        if lock == "all":
            cur = {"all"}
        else:
            cur.discard("all")
            cur.add(lock)
    else:
        cur.discard(lock)
    await state.sset(context, chat_id, "locks", sorted(cur))


def _message_matches(msg, lock: str) -> bool:
    ents = list(msg.entities or []) + list(msg.caption_entities or [])
    text = msg.text or msg.caption or ""

    def has_url() -> bool:
        for e in ents:
            if e.type == "url":
                return True
            if e.type == "text_link" and not INVITE_RE.search(e.url or ""):
                return True
        return bool(re.search(r"https?://", text, re.IGNORECASE)) and not INVITE_RE.search(text)

    def has_invite() -> bool:
        for e in ents:
            if e.type == "text_link" and INVITE_RE.search(e.url or ""):
                return True
        return bool(INVITE_RE.search(text))

    checks = {
        "urls": has_url,
        "invitelinks": has_invite,
        "forwards": lambda: getattr(msg, "forward_origin", None) is not None,
        "stickers": lambda: msg.sticker is not None,
        "gifs": lambda: msg.animation is not None,
        "videos": lambda: msg.video is not None,
        "videonotes": lambda: msg.video_note is not None,
        "photos": lambda: msg.photo is not None,
        "documents": lambda: msg.document is not None,
        "audio": lambda: msg.audio is not None,
        "voice": lambda: msg.voice is not None,
        "media": lambda: any(
            getattr(msg, t.rstrip("s") if t != "gifs" else "animation", None) is not None for t in MEDIA_TYPES
        ),
        "commands": lambda: (msg.text or "").startswith("/") and any(e.type == "bot_command" for e in ents),
        "anonchannel": lambda: msg.sender_chat is not None and msg.sender_chat.id != msg.chat_id,
    }
    fn = checks.get(lock)
    return bool(fn and fn())


async def check(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    msg = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    locks = await get_locks(context, chat.id)
    if not locks:
        return False

    can_delete = await _can_delete(context, chat.id)
    deleted_any = False

    if "anonchannel" in locks or "all" in locks:
        sender_chat = getattr(msg, "sender_chat", None)
        if sender_chat is not None and user is None:
            linked = getattr(chat, "linked_chat_id", None)
            if sender_chat.id != linked and sender_chat.id != chat.id and can_delete:
                await delete_message(msg)
                return True

    if user is None:
        return deleted_any

    for lock in LOCK_TYPES:
        if lock == "all":
            continue
        if lock not in locks and "all" not in locks:
            continue
        try:
            matched = _message_matches(msg, lock)
        except Exception:
            continue
        if matched:
            ok = await delete_message(msg)
            deleted_any = True
            if ok:
                try:
                    note = await context.bot.send_message(
                        chat.id,
                        await tr(
                            context, chat.id, "lock_hit",
                            name=mention(user.id, name_of(user)), type=lock.replace("_", " "),
                        ),
                        parse_mode=ParseMode.HTML,
                    )

                    async def _del():
                        await asyncio.sleep(15)
                        await delete_message(note)

                    context.application.create_task(_del())
                except TelegramError:
                    pass
                await log_event(
                    context,
                    f"🔒 <b>Lock hit ({lock})</b>\nChat: <code>{chat.id}</code>\nUser: <code>{user.id}</code>",
                )
            break
    return deleted_any


async def _can_delete(context, chat_id: int) -> bool:
    return await bot_can(context, chat_id, "can_delete_messages")


async def cmd_lock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(context, update.effective_chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "admins_only"))
        return
    if not context.args:
        types = ", ".join(t for t in LOCK_TYPES if t != "all") + ", all"
        await update.effective_message.reply_text(
            await tr(context, update.effective_chat.id, "lock_usage", types=types)
        )
        return
    lock = context.args[0].lower()
    if lock not in LOCK_TYPES:
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "lock_bad"))
        return
    await set_lock(context, update.effective_chat.id, lock, True)
    await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "lock_on", type=lock))


async def cmd_unlock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if not await is_user_admin(context, cid, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, cid, "admins_only"))
        return
    if not context.args:
        await update.effective_message.reply_text("/unlock <type>|all")
        return
    lock = context.args[0].lower()
    if lock not in LOCK_TYPES:
        await update.effective_message.reply_text(await tr(context, cid, "lock_bad"))
        return
    await set_lock(context, cid, lock, False)
    await update.effective_message.reply_text(await tr(context, cid, "lock_off", type=lock))


async def cmd_locks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    locks = await get_locks(context, cid)
    if not locks:
        await update.effective_message.reply_text(await tr(context, cid, "locks_none"))
        return
    pretty = ", ".join(sorted(locks))
    await update.effective_message.reply_text(await tr(context, cid, "locks_list", list=pretty))


def register(app):
    from telegram.ext import CommandHandler

    app.add_handler(CommandHandler("lock", admin_only(cmd_lock)))
    app.add_handler(CommandHandler("unlock", admin_only(cmd_unlock)))
    app.add_handler(CommandHandler("locks", cmd_locks))
