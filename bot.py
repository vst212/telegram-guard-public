import logging
import sys

from telegram import BotCommand, Update
from telegram.ext import Application, ApplicationBuilder, ContextTypes

from config import BOT_TOKEN, DB_PATH
from guard import (
    analytics,
    antiflood,
    captcha,
    federation,
    i18n,
    locks,
    moderation,
    pipeline,
    settings,
    welcome,
    words,
)
from guard.db import Database

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("guard")

PUBLIC_COMMANDS = [
    BotCommand("start", "Start the bot and add it to a group"),
    BotCommand("help", "Quick command guide"),
    BotCommand("helpall", "Full English command book"),
    BotCommand("lang", "Change bot language"),
    BotCommand("captcha", "Configure join verification"),
    BotCommand("captchatimeout", "Set verification time limit"),
    BotCommand("captchakick", "Kick users who fail verification"),
    BotCommand("captchastrict", "Delete messages until verified"),
    BotCommand("underattack", "Activate raid shield"),
    BotCommand("setminage", "Reject newly-created accounts"),
    BotCommand("antiflood", "Toggle flood protection"),
    BotCommand("setflood", "Set messages allowed per window"),
    BotCommand("setfloodtime", "Set flood time window"),
    BotCommand("setfloodaction", "Set flood punishment"),
    BotCommand("antiraid", "Toggle raid detection"),
    BotCommand("setraidmax", "Set joins that trigger raid mode"),
    BotCommand("setraidwindow", "Set raid detection window"),
    BotCommand("setraidduration", "Set raid shield duration"),
    BotCommand("cas", "Toggle global CAS spam-list bans"),
    BotCommand("warn", "Warn a user"),
    BotCommand("dwarn", "Delete message and warn user"),
    BotCommand("warns", "Show user warnings"),
    BotCommand("resetwarns", "Reset user warnings"),
    BotCommand("warnlimit", "Set warnings before punishment"),
    BotCommand("warnaction", "Set warn-limit punishment"),
    BotCommand("ban", "Ban a user"),
    BotCommand("tban", "Temporarily ban a user"),
    BotCommand("unban", "Unban a user"),
    BotCommand("mute", "Mute a user"),
    BotCommand("tmute", "Temporarily mute a user"),
    BotCommand("unmute", "Unmute a user"),
    BotCommand("kick", "Kick a user"),
    BotCommand("pin", "Pin a message"),
    BotCommand("unpin", "Unpin a message"),
    BotCommand("report", "Report a message to admins"),
    BotCommand("reports", "Toggle reports"),
    BotCommand("approve", "Exempt a trusted user from filters"),
    BotCommand("disapprove", "Remove trusted-user exemption"),
    BotCommand("approvals", "List trusted users"),
    BotCommand("lock", "Lock a content type"),
    BotCommand("unlock", "Unlock a content type"),
    BotCommand("locks", "Show active locks"),
    BotCommand("addblocklist", "Add a blocked word"),
    BotCommand("rmblocklist", "Remove a blocked word"),
    BotCommand("blocklists", "List blocked words"),
    BotCommand("blocklistmode", "Set punishment for blocked words"),
    BotCommand("filter", "Add keyword auto-reply"),
    BotCommand("stop", "Remove keyword auto-reply"),
    BotCommand("filters", "List keyword auto-replies"),
    BotCommand("save", "Save a note"),
    BotCommand("clear", "Delete a note"),
    BotCommand("notes", "List notes"),
    BotCommand("get", "Get a note"),
    BotCommand("newfed", "Create a federation"),
    BotCommand("delfed", "Delete your federations"),
    BotCommand("fedinfo", "Show federation info"),
    BotCommand("joinfed", "Join this group to a federation"),
    BotCommand("leavefed", "Leave the group's federation"),
    BotCommand("fpromote", "Promote a federation admin"),
    BotCommand("fdemote", "Demote a federation admin"),
    BotCommand("fban", "Federation-ban a user"),
    BotCommand("unfban", "Remove a federation ban"),
    BotCommand("fbans", "List federation bans"),
    BotCommand("setwelcome", "Set welcome message"),
    BotCommand("welcome", "Toggle welcome message"),
    BotCommand("resetwelcome", "Reset welcome message"),
    BotCommand("setgoodbye", "Set goodbye message"),
    BotCommand("goodbye", "Toggle goodbye message"),
    BotCommand("resetgoodbye", "Reset goodbye message"),
    BotCommand("rules", "Show group rules"),
    BotCommand("setrules", "Set group rules"),
    BotCommand("clearrules", "Clear group rules"),
    BotCommand("cleanservice", "Toggle cleanup of join/leave messages"),
    BotCommand("cleanwelcome", "Toggle cleanup of old welcome messages"),
    BotCommand("delcmds", "Toggle deletion of command messages"),
    BotCommand("stats", "Show group activity stats"),
    BotCommand("top", "Show weekly active leaderboard"),
    BotCommand("me", "Show your personal stats"),
    BotCommand("info", "Look up a user's info"),
    BotCommand("id", "Show chat/user IDs"),
    BotCommand("ping", "Check bot latency"),
    BotCommand("settings", "Show live group configuration"),
]


async def post_init(app: Application) -> None:
    db = Database(DB_PATH)
    await db.connect()
    app.bot_data["db"] = db
    app.bot_data["pending"] = {}
    app.bot_data.setdefault("settings_cache", {})
    app.bot_data.setdefault("admincache", {})
    app.bot_data.setdefault("approval_cache", {})
    try:
        await app.bot.set_my_commands(PUBLIC_COMMANDS)
    except Exception:
        log.warning("Could not register bot commands", exc_info=True)
    me = await app.bot.get_me()
    app.bot_data["me"] = me
    log.info("Guard up as @%s", me.username)

    if app.job_queue:
        app.job_queue.run_repeating(flush_stats, interval=45, first=45, name="stats_flush")


async def flush_stats(context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        await analytics.flush(context)
    except Exception:
        log.exception("stats flush failed")


async def post_shutdown(app: Application) -> None:
    db = app.bot_data.get("db")
    if db:
        await db.close()


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Update error:", exc_info=context.error)


def main() -> None:
    if not BOT_TOKEN:
        print("BOT_TOKEN is missing. Copy .env.example to .env and fill it in.")
        sys.exit(1)
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    pipeline.register(app)
    i18n.register(app)
    captcha.register(app)
    moderation.register(app)
    locks.register(app)
    words.register(app)
    antiflood.register(app)
    federation.register(app)
    welcome.register(app)
    analytics.register(app)
    settings.register(app)
    app.add_error_handler(on_error)

    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
