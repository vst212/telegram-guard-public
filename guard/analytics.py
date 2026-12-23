from datetime import datetime, timedelta, timezone

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from telegram.helpers import mention_html


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _days_back(n: int) -> list[str]:
    base = datetime.now(timezone.utc).date()
    return [(base - timedelta(days=i)).isoformat() for i in range(n)]


def _buffers(context):
    msgs = context.bot_data.setdefault("stat_msgs", {})
    events = context.bot_data.setdefault("stat_events", {})
    return msgs, events


def count_message(context, chat_id: int, user_id: int) -> None:
    if user_id is None:
        return
    msgs, _ = _buffers(context)
    key = (_today(), chat_id, user_id)
    msgs[key] = msgs.get(key, 0) + 1
    cache_user(context, None, user_id, throttle=True)


async def event(context, chat_id: int, kind: str) -> None:
    _, events = _buffers(context)
    key = (_today(), chat_id, kind)
    events[key] = events.get(key, 0) + 1


async def event_by_ids(context, chat_id: int, kind: str) -> None:
    await event(context, chat_id, kind)


def cache_user(context, user, user_id: int, throttle: bool = False) -> None:
    stamps = context.bot_data.setdefault("ucache_ts", {})
    now = datetime.now(timezone.utc).timestamp()
    key = user_id or 0
    if throttle and now < stamps.get(key, 0):
        return
    if user is None:
        stamps[key] = now + 600
        return

    async def _write():
        db = context.bot_data["db"]
        await db.execute(
            "INSERT INTO users_cache(user_id,first_name,username) VALUES(?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET first_name=excluded.first_name, username=excluded.username",
            (user.id, user.first_name, user.username),
        )

    context.application.create_task(_write())
    stamps[key] = now + 600


async def flush(context: ContextTypes.DEFAULT_TYPE) -> None:
    db = context.bot_data["db"]
    msgs, events = _buffers(context)
    for (day, chat_id, user_id), n in list(msgs.items()):
        await db.execute(
            "INSERT INTO stats_messages(day,chat_id,user_id,count) VALUES(?,?,?,?) "
            "ON CONFLICT(day,chat_id,user_id) DO UPDATE SET count=count+excluded.count",
            (day, chat_id, user_id, n),
        )
        msgs.pop((day, chat_id, user_id), None)
    for (day, chat_id, kind), n in list(events.items()):
        await db.execute(
            "INSERT INTO stats_events(day,chat_id,kind,count) VALUES(?,?,?,?) "
            "ON CONFLICT(day,chat_id,kind) DO UPDATE SET count=count+excluded.count",
            (day, chat_id, kind, n),
        )
        events.pop((day, chat_id, kind), None)


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text("Use /stats in a group.")
        return
    db = context.bot_data["db"]
    today = _today()
    week = _days_back(7)

    def qmarks(days: list[str]) -> str:
        return ",".join("?" for _ in days)

    r_today = await db.fetchone(
        f"SELECT COALESCE(SUM(count),0) s, COUNT(DISTINCT user_id) u FROM stats_messages WHERE day=? AND chat_id=?",
        (today, chat.id),
    )
    r_week = await db.fetchone(
        f"SELECT COALESCE(SUM(count),0) s, COUNT(DISTINCT user_id) u FROM stats_messages WHERE day IN ({qmarks(week)}) AND chat_id=?",
        (*week, chat.id),
    )
    ev = {}
    for kind in ("joins", "leaves", "warns", "bans", "kicks", "mutes"):
        row = await db.fetchone(
            f"SELECT COALESCE(SUM(count),0) s FROM stats_events WHERE day IN ({qmarks(week)}) AND chat_id=? AND kind=?",
            (*week, chat.id, kind),
        )
        ev[kind] = row["s"] if row else 0
    text = (
        f"📊 <b>Stats for {chat.title}</b>\n\n"
        f"Today: <b>{r_today['s']}</b> messages by {r_today['u']} users\n"
        f"Last 7 days: <b>{r_week['s']}</b> messages by {r_week['u']} users\n\n"
        f"Joins (7d): {ev['joins']} | Leaves: {ev['leaves']}\n"
        f"Warns: {ev['warns']} | Bans: {ev['bans']} | Kicks: {ev['kicks']} | Mutes: {ev['mutes']}"
    )
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text("Use /top in a group.")
        return
    db = context.bot_data["db"]
    week = _days_back(7)
    marks = ",".join("?" for _ in week)
    rows = await db.fetchall(
        f"SELECT user_id, SUM(count) s FROM stats_messages WHERE day IN ({marks}) AND chat_id=? "
        "GROUP BY user_id ORDER BY s DESC LIMIT 10",
        (*week, chat.id),
    )
    if not rows:
        await update.effective_message.reply_text("No message data yet.")
        return
    lines = []
    for i, r in enumerate(rows, 1):
        urow = await db.fetchone("SELECT first_name,username FROM users_cache WHERE user_id=?", (r["user_id"],))
        if urow:
            name = urow["first_name"] or ("@" + urow["username"] if urow["username"] else str(r["user_id"]))
        else:
            name = str(r["user_id"])
        lines.append(f"{i}. {mention_html(r['user_id'], name)} — {r['s']}")
    await update.effective_message.reply_text("🏆 <b>Top active (7 days)</b>\n" + "\n".join(lines), parse_mode=ParseMode.HTML)


async def cmd_me(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    user = update.effective_user
    if chat.type == "private":
        await update.effective_message.reply_text("Use /me in a group.")
        return
    db = context.bot_data["db"]
    today = _today()
    week = _days_back(7)
    marks = ",".join("?" for _ in week)
    r_t = await db.fetchone(
        "SELECT COALESCE(SUM(count),0) s FROM stats_messages WHERE day=? AND chat_id=? AND user_id=?",
        (today, chat.id, user.id),
    )
    r_w = await db.fetchone(
        f"SELECT COALESCE(SUM(count),0) s FROM stats_messages WHERE day IN ({marks}) AND chat_id=? AND user_id=?",
        (*week, chat.id, user.id),
    )
    rank_row = await db.fetchone(
        f"""SELECT rank FROM (
                SELECT user_id, RANK() OVER (ORDER BY SUM(count) DESC) rank
                FROM stats_messages WHERE day IN ({marks}) AND chat_id=? GROUP BY user_id
            ) WHERE user_id=?""",
        (*week, chat.id, user.id),
    )
    rank = rank_row["rank"] if rank_row else "-"
    warn_row = await db.fetchone("SELECT count FROM warns WHERE chat_id=? AND user_id=?", (chat.id, user.id))
    warns = warn_row["count"] if warn_row else 0
    await update.effective_message.reply_text(
        f"👤 You in this chat:\nToday: {r_t['s']} msgs\nWeek: {r_w['s']} msgs (rank #{rank})\nWarnings: {warns}"
    )


def register(app):
    from telegram.ext import CommandHandler

    app.add_handler(CommandHandler(["stats", "stat"], cmd_stats))
    app.add_handler(CommandHandler("top", cmd_top))
    app.add_handler(CommandHandler("me", cmd_me))
