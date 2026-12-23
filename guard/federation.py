import secrets

from telegram import Update
from telegram.ext import CommandHandler, ContextTypes

from guard import state
from guard.i18n import tr
from guard.permissions import admin_if_group, admin_only
from guard.utils import ban_user, extract_target, is_user_admin, log_event


async def get_chat_fed(context, chat_id: int) -> dict | None:
    fed_id = await state.sget(context, chat_id, "federation", None)
    if not fed_id:
        return None
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT * FROM feds WHERE fed_id=?", (fed_id,))
    return dict(row) if row else None


async def fed_banned(context, chat_id: int, user_id: int) -> bool:
    fed = await get_chat_fed(context, chat_id)
    if not fed:
        return False
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT 1 FROM fed_bans WHERE fed_id=? AND user_id=?", (fed["fed_id"], user_id))
    return row is not None


async def _is_fed_admin(context, fed: dict, user_id: int) -> bool:
    if fed["owner_id"] == user_id:
        return True
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT 1 FROM fed_admins WHERE fed_id=? AND user_id=?", (fed["fed_id"], user_id))
    return row is not None


def _fed_chats_sync(chats_val) -> list[int]:
    return list(chats_val or [])


async def _chats_of_fed(context, fed_id: str) -> list[int]:
    db = context.bot_data["db"]
    rows = await db.fetchall("SELECT chat_id FROM settings WHERE key='federation' AND value=?", (f'"{fed_id}"',))
    return [r["chat_id"] for r in rows]


async def cmd_newfed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("/newfed <name>")
        return
    db = context.bot_data["db"]
    name = " ".join(context.args)[:64]
    fed_id = secrets.token_hex(4)
    await db.execute("INSERT INTO feds(fed_id,owner_id,name) VALUES(?,?,?)", (fed_id, update.effective_user.id, name))
    cid = update.effective_chat.id
    await update.effective_message.reply_text(
        await tr(context, cid, "fed_created", name=name, fid=fed_id),
        parse_mode="HTML",
    )


async def cmd_delfed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = context.bot_data["db"]
    if not context.args or context.args[0].lower() != "confirm":
        await update.effective_message.reply_text("/delfed confirm")
        return
    rows = await db.fetchall("SELECT fed_id FROM feds WHERE owner_id=?", (update.effective_user.id,))
    if not rows:
        await update.effective_message.reply_text("/delfed confirm ✖")
        return
    for r in rows:
        await db.execute("DELETE FROM fed_bans WHERE fed_id=?", (r["fed_id"],))
        await db.execute("DELETE FROM fed_admins WHERE fed_id=?", (r["fed_id"],))
        await db.execute("DELETE FROM feds WHERE fed_id=?", (r["fed_id"],))
    await update.effective_message.reply_text(f"🗑 {len(rows)}")


async def cmd_fedinfo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    db = context.bot_data["db"]
    if chat.type != "private":
        fed = await get_chat_fed(context, chat.id)
        if not fed:
            await update.effective_message.reply_text(await tr(context, chat.id, "not_in_fed"))
            return
    elif context.args:
        row = await db.fetchone("SELECT * FROM feds WHERE fed_id=?", (context.args[0],))
        fed = dict(row) if row else None
        if not fed:
            await update.effective_message.reply_text("?")
            return
    else:
        rows = await db.fetchall("SELECT * FROM feds WHERE owner_id=?", (update.effective_user.id,))
        if not rows:
            await update.effective_message.reply_text("/newfed <name>")
            return
        fed = dict(rows[0])
    bans = await db.fetchone("SELECT COUNT(*) c FROM fed_bans WHERE fed_id=?", (fed["fed_id"],))
    admins = await db.fetchall("SELECT user_id FROM fed_admins WHERE fed_id=?", (fed["fed_id"],))
    admin_list = ", ".join(str(a["user_id"]) for a in admins) or "none"
    cid = update.effective_chat.id
    o = await tr(context, cid, "fi_owner")
    a = await tr(context, cid, "fi_admins")
    b = await tr(context, cid, "fi_bans")
    await update.effective_message.reply_text(
        f"🏛 <b>{fed['name']}</b> (<code>{fed['fed_id']}</code>)\n"
        f"{o} <code>{fed['owner_id']}</code>\n"
        f"{a} {admin_list}\n"
        f"{b} {bans['c'] if bans else 0}",
        parse_mode="HTML",
    )


async def cmd_joinfed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text(await tr(context, chat.id, "use_grp"))
        return
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    if not context.args:
        await update.effective_message.reply_text("/joinfed <fed_id>")
        return
    db = context.bot_data["db"]
    row = await db.fetchone("SELECT * FROM feds WHERE fed_id=?", (context.args[0],))
    if not row:
        await update.effective_message.reply_text("?")
        return
    await state.sset(context, chat.id, "federation", row["fed_id"])
    await update.effective_message.reply_text(
        await tr(context, chat.id, "joined_fed", name=row["name"]),
        parse_mode="HTML",
    )


async def cmd_leavefed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        return
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    fed = await get_chat_fed(context, chat.id)
    if not fed:
        await update.effective_message.reply_text(await tr(context, chat.id, "not_in_fed"))
        return
    await state.sdel(context, chat.id, "federation")
    await update.effective_message.reply_text(await tr(context, chat.id, "left_fed", name=fed["name"]))


async def _resolve_fed_for_owner(context, user_id: int, fed_arg: str | None):
    db = context.bot_data["db"]
    if fed_arg:
        row = await db.fetchone("SELECT * FROM feds WHERE fed_id=?", (fed_arg,))
        fed = dict(row) if row else None
        if fed and await _is_fed_admin(context, fed, user_id):
            return fed
        return None
    rows = await db.fetchall("SELECT * FROM feds WHERE owner_id=? LIMIT 2", (user_id,))
    if len(rows) == 1:
        return dict(rows[0])
    return None


async def cmd_fpromote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    target, rest = extract_target(update, context.args)
    if target is None:
        await update.effective_message.reply_text("/fpromote @user")
        return
    db = context.bot_data["db"]
    fed = None
    if update.effective_chat.type != "private":
        fed = await get_chat_fed(context, update.effective_chat.id)
    if not fed:
        rows = await db.fetchall("SELECT * FROM feds WHERE owner_id=?", (update.effective_user.id,))
        fed = dict(rows[0]) if rows else None
    if not fed or fed["owner_id"] != update.effective_user.id:
        await update.effective_message.reply_text("✖")
        return
    await db.execute("INSERT OR IGNORE INTO fed_admins(fed_id,user_id) VALUES(?,?)", (fed["fed_id"], target.id))
    await update.effective_message.reply_text(f"⭐ {fed['name']} ⬆")


async def cmd_fdemote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    target, rest = extract_target(update, context.args)
    if target is None:
        await update.effective_message.reply_text("/fdemote @user")
        return
    db = context.bot_data["db"]
    rows = await db.fetchall("SELECT * FROM feds WHERE owner_id=?", (update.effective_user.id,))
    for fed_row in rows:
        await db.execute("DELETE FROM fed_admins WHERE fed_id=? AND user_id=?", (fed_row["fed_id"], target.id))
    await update.effective_message.reply_text("⬇")


async def cmd_fban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    target, rest = extract_target(update, context.args)
    if target is None:
        await update.effective_message.reply_text("/fban @user [reason]")
        return
    reason = " ".join(rest).strip() or "No reason given"
    db = context.bot_data["db"]
    fed = None
    if update.effective_chat.type != "private":
        fed = await get_chat_fed(context, update.effective_chat.id)
    if fed and not await _is_fed_admin(context, fed, update.effective_user.id):
        fed = None
    if not fed:
        rows = await db.fetchall("SELECT * FROM feds WHERE owner_id=? LIMIT 5", (update.effective_user.id,))
        if len(rows) >= 1 and update.effective_chat.type == "private" and not context.args:
            await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "no_fed_ctx"))
            return
        if len(rows) == 1:
            fed = dict(rows[0])
    if not fed:
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "no_fed_ctx"))
        return
    await db.execute(
        "INSERT INTO fed_bans(fed_id,user_id,reason) VALUES(?,?,?) "
        "ON CONFLICT(fed_id,user_id) DO UPDATE SET reason=excluded.reason",
        (fed["fed_id"], target.id, reason),
    )
    chat_ids = await _chats_of_fed(context, fed["fed_id"])
    done = 0
    for cid in chat_ids:
        if await ban_user(context, cid, target.id):
            done += 1
    await update.effective_message.reply_text(
        await tr(
            context, update.effective_chat.id, "fban_done",
            uid=target.id, name=fed["name"], done=done, total=len(chat_ids), reason=reason,
        ),
        parse_mode="HTML",
    )
    await log_event(
        context,
        f"⛓ <b>Fed-ban</b> [{fed['name']}]\nUser: <code>{target.id}</code>\nBy: {update.effective_user.id}\nReason: {reason}",
    )
    from guard import analytics

    await analytics.event_by_ids(context, update.effective_chat.id, "bans")


async def cmd_unfban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    target, rest = extract_target(update, context.args)
    if target is None:
        await update.effective_message.reply_text("/unfban @user")
        return
    db = context.bot_data["db"]
    fed = None
    if update.effective_chat.type != "private":
        fed = await get_chat_fed(context, update.effective_chat.id)
        if fed and not await _is_fed_admin(context, fed, update.effective_user.id):
            fed = None
    if not fed:
        rows = await db.fetchall("SELECT * FROM feds WHERE owner_id=? LIMIT 1", (update.effective_user.id,))
        fed = dict(rows[0]) if rows else None
    if not fed:
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "no_fed_ctx"))
        return
    await db.execute("DELETE FROM fed_bans WHERE fed_id=? AND user_id=?", (fed["fed_id"], target.id))
    await update.effective_message.reply_text(f"⛓ ➖ {fed['name']}")


async def cmd_fbans(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = context.bot_data["db"]
    fed = None
    if update.effective_chat.type != "private":
        fed = await get_chat_fed(context, update.effective_chat.id)
    if not fed:
        rows = await db.fetchall("SELECT * FROM feds WHERE owner_id=? LIMIT 1", (update.effective_user.id,))
        fed = dict(rows[0]) if rows else None
    if not fed:
        await update.effective_message.reply_text(await tr(context, update.effective_chat.id, "no_fed_ctx"))
        return
    rows = await db.fetchall("SELECT user_id,reason FROM fed_bans WHERE fed_id=? LIMIT 30", (fed["fed_id"],))
    total = await db.fetchone("SELECT COUNT(*) c FROM fed_bans WHERE fed_id=?", (fed["fed_id"],))
    if not rows:
        await update.effective_message.reply_text(f"⛓ {fed['name']} ∅")
        return
    lines = [f"• <code>{r['user_id']}</code> — {r['reason']}" for r in rows]
    await update.effective_message.reply_text(
        f"⛓ {fed['name']} ({total['c'] if total else 0}):\n" + "\n".join(lines),
        parse_mode="HTML",
    )


def register(app):
    app.add_handler(CommandHandler("newfed", admin_if_group(cmd_newfed)))
    app.add_handler(CommandHandler("delfed", admin_if_group(cmd_delfed)))
    app.add_handler(CommandHandler(["fedinfo", "fed"], admin_if_group(cmd_fedinfo)))
    app.add_handler(CommandHandler("joinfed", admin_only(cmd_joinfed)))
    app.add_handler(CommandHandler("leavefed", admin_only(cmd_leavefed)))
    app.add_handler(CommandHandler("fpromote", admin_if_group(cmd_fpromote)))
    app.add_handler(CommandHandler("fdemote", admin_if_group(cmd_fdemote)))
    app.add_handler(CommandHandler("fban", admin_if_group(cmd_fban)))
    app.add_handler(CommandHandler("unfban", admin_if_group(cmd_unfban)))
    app.add_handler(CommandHandler("fbans", admin_if_group(cmd_fbans)))
