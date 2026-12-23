import html
import re
import time
from datetime import datetime, timedelta, timezone

from telegram import ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatMemberStatus, ChatType
from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import ContextTypes

from config import LOG_CHANNEL

NO_PERMS = ChatPermissions(
    can_send_messages=False,
    can_send_audios=False,
    can_send_documents=False,
    can_send_photos=False,
    can_send_videos=False,
    can_send_video_notes=False,
    can_send_voice_notes=False,
    can_send_polls=False,
    can_send_other_messages=False,
    can_add_web_page_previews=False,
)

FULL_PERMS = ChatPermissions(
    can_send_messages=True,
    can_send_audios=True,
    can_send_documents=True,
    can_send_photos=True,
    can_send_videos=True,
    can_send_video_notes=True,
    can_send_voice_notes=True,
    can_send_polls=True,
    can_send_other_messages=True,
    can_add_web_page_previews=True,
    can_invite_users=True,
)

ADMIN_TTL = 60

# Telegram delivers messages from anonymous admins with this synthetic sender.
# Only admins are permitted to post anonymously as the group.
ANON_ADMIN_BOT_ID = 1087968824


async def get_chat_member(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int):
    try:
        return await context.bot.get_chat_member(chat_id, user_id)
    except (BadRequest, Forbidden, TelegramError):
        return None


async def is_user_admin(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    if user_id == ANON_ADMIN_BOT_ID:
        return True
    cache = context.bot_data.setdefault("admincache", {})
    entry = cache.get((chat_id, user_id))
    now = time.monotonic()
    if entry and now - entry[1] < ADMIN_TTL:
        return entry[0]
    member = await get_chat_member(context, chat_id, user_id)
    result = bool(member and member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER))
    cache[(chat_id, user_id)] = (result, now)
    return result


async def is_sender_chat_admin(context: ContextTypes.DEFAULT_TYPE, update: Update) -> bool:
    msg = update.effective_message
    if msg and msg.sender_chat and msg.sender_chat.id == update.effective_chat.id:
        return True
    return False


async def bot_can(context: ContextTypes.DEFAULT_TYPE, chat_id: int, right: str) -> bool:
    me = context.bot_data.get("me")
    if me is None:
        me = await context.bot.get_me()
        context.bot_data["me"] = me
    member = await get_chat_member(context, chat_id, me.id)
    if not member:
        return False
    if member.status == ChatMemberStatus.OWNER:
        return True
    if member.status != ChatMemberStatus.ADMINISTRATOR:
        return False
    return bool(getattr(member, right, False))


def parse_time(text: str | None) -> int | None:
    if not text:
        return None
    m = re.fullmatch(r"(\d+)\s*(s|m|h|d|w)?", text.strip().lower())
    if not m:
        return None
    n = int(m.group(1))
    mult = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800, "": 60}[m.group(2) or ""]
    return n * mult


def fmt_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    d, r = divmod(seconds, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    parts = []
    if d:
        parts.append(f"{d}d")
    if h:
        parts.append(f"{h}h")
    if m:
        parts.append(f"{m}m")
    if s or not parts:
        parts.append(f"{s}s")
    return " ".join(parts)


def mention(user_id: int, name: str | None) -> str:
    safe = html.escape(name or "User")
    return f'<a href="tg://user?id={user_id}">{safe}</a>'


def name_of(user) -> str:
    if user is None:
        return "Unknown"
    parts = [p for p in (user.first_name, user.last_name) if p]
    return " ".join(parts) or (user.username or "Unknown")


def extract_target(update: Update, args: list[str]):
    msg = update.effective_message
    if msg and msg.reply_to_message and msg.reply_to_message.from_user:
        user = msg.reply_to_message.from_user
        rest = args[:]
        return user, rest
    if msg and msg.reply_to_message and getattr(msg.reply_to_message, "sender_chat", None):
        return None, args
    if not args:
        return None, []
    token = args[0].strip()
    user_id = None
    username = None
    if token.startswith("@") and len(token) > 1:
        username = token[1:]
    elif token.lstrip("-").isdigit():
        user_id = int(token)
    else:
        return None, args
    rest = args[1:]

    class _StubUser:
        pass

    stub = _StubUser()
    stub.id = user_id
    stub.username = username
    stub.first_name = username or str(user_id)
    stub.last_name = None
    stub.is_bot = False
    return stub, rest


def extract_reason(args: list[str]) -> str:
    return " ".join(args).strip()


BUTTON_RE = re.compile(r"\[([^\]]+)\]\(buttonurl://([^)]+)\)")


def parse_buttons(text: str):
    buttons = BUTTON_RE.findall(text or "")
    clean = BUTTON_RE.sub("", text or "").rstrip()
    if not buttons:
        return clean, None
    kb = [[InlineKeyboardButton(label.strip(), url=url.strip()) for label, url in buttons]]
    return clean, InlineKeyboardMarkup(kb)


class _SafeDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def fill_template(text: str, **values) -> str:
    if not text:
        return ""
    try:
        return text.format_map(_SafeDict(values))
    except Exception:
        return text


async def log_event(context: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    if not LOG_CHANNEL:
        return
    try:
        await context.bot.send_message(LOG_CHANNEL, text, parse_mode="HTML", disable_web_page_preview=True)
    except TelegramError:
        pass


async def delete_message(msg) -> bool:
    if msg is None:
        return False
    try:
        await msg.delete()
        return True
    except Exception:
        return False


async def kick_user(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    try:
        await context.bot.ban_chat_member(chat_id, user_id)
        await context.bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
        return True
    except (BadRequest, Forbidden, TelegramError):
        return False


async def mute_user(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, until: datetime | None = None) -> bool:
    try:
        await context.bot.restrict_chat_member(chat_id, user_id, permissions=NO_PERMS, until_date=until)
        return True
    except (BadRequest, Forbidden, TelegramError):
        return False


async def unmute_user(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    try:
        await context.bot.restrict_chat_member(chat_id, user_id, permissions=FULL_PERMS)
        return True
    except (BadRequest, Forbidden, TelegramError):
        return False


async def ban_user(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, until: datetime | None = None) -> bool:
    try:
        await context.bot.ban_chat_member(chat_id, user_id, until_date=until)
        return True
    except (BadRequest, Forbidden, TelegramError):
        return False


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def utc_ts() -> float:
    return datetime.now(timezone.utc).timestamp()


def is_group(chat) -> bool:
    return chat is not None and chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)
