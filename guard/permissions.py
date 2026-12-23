"""Access control for a public, multi-tenant Telegram bot.

A public bot must never trust a global owner/sudo list for any group: the
only people allowed to configure a group are that group's own Telegram
admins. These decorators centralise the check used by command handlers.
"""

from functools import wraps

from telegram.constants import ChatType
from telegram.ext import ContextTypes

from guard.i18n import tr
from guard.utils import is_user_admin


def admin_only(handler):
    """Allow only admins of the current group; reject private chats."""

    @wraps(handler)
    async def wrapped(update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        msg = update.effective_message
        user = update.effective_user
        if chat is None or msg is None:
            return
        if chat.type == ChatType.PRIVATE:
            await msg.reply_text(await tr(context, chat.id, "use_grp"))
            return
        if user is None or not await is_user_admin(context, chat.id, user.id):
            await msg.reply_text(await tr(context, chat.id, "admins_only"))
            return
        return await handler(update, context)

    return wrapped


def admin_if_group(handler):
    """Allow in private chats; require group-admin rights inside groups."""

    @wraps(handler)
    async def wrapped(update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        msg = update.effective_message
        user = update.effective_user
        if chat is None or msg is None:
            return
        if chat.type != ChatType.PRIVATE:
            if user is None or not await is_user_admin(context, chat.id, user.id):
                await msg.reply_text(await tr(context, chat.id, "admins_only"))
                return
        return await handler(update, context)

    return wrapped
