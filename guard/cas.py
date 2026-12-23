import time

import httpx
from telegram.ext import ContextTypes

from config import CAS_API

_cache: dict[int, tuple[bool, float]] = {}
TTL = 6 * 3600


async def is_cas_banned(user_id: int) -> bool:
    now = time.monotonic()
    hit = _cache.get(user_id)
    if hit and now - hit[1] < TTL:
        return hit[0]
    banned = False
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(f"{CAS_API}/check", params={"user_id": user_id})
            if r.status_code == 200:
                data = r.json()
                banned = bool(data.get("ok"))
            else:
                banned = False
    except (httpx.HTTPError, ValueError):
        banned = False
    _cache[user_id] = (banned, now)
    return banned


def cas_url(user_id: int) -> str:
    return f"https://cas.chat/query?u={user_id}"


async def cas_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> bool:
    settings = context.bot_data.setdefault("settings_cache", {})
    key = (chat_id, "cas_enabled")
    val = settings.get(key)
    if val is None:
        db = context.bot_data["db"]
        stored = await db.get_setting(chat_id, "cas_enabled", True)
        val = bool(stored)
        settings[key] = val
    return val


async def set_cas(context: ContextTypes.DEFAULT_TYPE, chat_id: int, enabled: bool) -> None:
    db = context.bot_data["db"]
    await db.set_setting(chat_id, "cas_enabled", bool(enabled))
    context.bot_data.setdefault("settings_cache", {})[(chat_id, "cas_enabled")] = bool(enabled)
