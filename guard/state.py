from telegram.ext import ContextTypes


async def sget(context: ContextTypes.DEFAULT_TYPE, chat_id: int, key: str, default=None):
    cache = context.bot_data.setdefault("settings_cache", {})
    ck = (chat_id, key)
    if ck in cache:
        return cache[ck]
    db = context.bot_data["db"]
    val = await db.get_setting(chat_id, key, "__missing__")
    if val == "__missing__":
        val = default
    cache[ck] = val
    return val


async def sset(context: ContextTypes.DEFAULT_TYPE, chat_id: int, key: str, value) -> None:
    db = context.bot_data["db"]
    await db.set_setting(chat_id, key, value)
    context.bot_data.setdefault("settings_cache", {})[(chat_id, key)] = value


async def sdel(context: ContextTypes.DEFAULT_TYPE, chat_id: int, key: str) -> None:
    db = context.bot_data["db"]
    await db.del_setting(chat_id, key)
    context.bot_data.get("settings_cache", {}).pop((chat_id, key), None)


def sclear(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    cache = context.bot_data.get("settings_cache", {})
    for ck in [k for k in cache if k[0] == chat_id]:
        cache.pop(ck, None)


def is_approved_sync(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, val) -> bool:
    return bool(val)


async def is_approved(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    cache = context.bot_data.setdefault("approval_cache", {})
    ck = (chat_id, user_id)
    hit = cache.get(ck)
    if hit is not None and hit[1] > __import__("time").monotonic():
        return hit[0]
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT 1 FROM approvals WHERE chat_id=? AND user_id=?", (chat_id, user_id))
    result = row is not None
    cache[ck] = (result, __import__("time").monotonic() + 120)
    return result


def bust_approval(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> None:
    context.bot_data.get("approval_cache", {}).pop((chat_id, user_id), None)
