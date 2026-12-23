from telegram import Update
from telegram.constants import ChatType
from telegram.error import TelegramError
from telegram.ext import ApplicationHandlerStop, ContextTypes, MessageHandler, filters

from guard import analytics, antiflood, captcha, locks, state, words
from guard.utils import delete_message, is_user_admin
from guard.state import is_approved


def _sender_chat(update: Update):
    return getattr(update.effective_message, "sender_chat", None)


async def on_group_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    chat = update.effective_chat
    user = update.effective_user

    if msg is None or chat is None or chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return

    is_edit = update.edited_message is not None
    sender_chat = _sender_chat(update)
    linked = getattr(chat, "linked_chat_id", None)
    trusted_sender_chat = bool(
        sender_chat and (sender_chat.id == chat.id or (linked and sender_chat.id == linked))
    )

    if user is None:
        if not trusted_sender_chat:
            if await words.check_blocklist(update, context):
                raise ApplicationHandlerStop()
            if await locks.check(update, context):
                raise ApplicationHandlerStop()
        return

    analytics.count_message(context, chat.id, user.id)

    if trusted_sender_chat:
        admin = True
        approved = True
    else:
        admin = await is_user_admin(context, chat.id, user.id)
        approved = False if admin or sender_chat is not None else await is_approved(context, chat.id, user.id)

    if not admin and sender_chat is None:
        handled = await captcha.gate(update, context)
        if handled:
            raise ApplicationHandlerStop()

    if not admin and not approved:
        if await words.check_blocklist(update, context):
            raise ApplicationHandlerStop()
        if await locks.check(update, context):
            raise ApplicationHandlerStop()
        if await antiflood.check_flood(update, context):
            raise ApplicationHandlerStop()

    if not is_edit:
        if bool(await state.sget(context, chat.id, "del_cmds", False)) and (msg.text or "").startswith("/"):
            await delete_message(msg)

        try:
            await words.check_filters_notes(update, context)
        except TelegramError:
            pass


async def on_service_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    chat = update.effective_chat
    if not msg or chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return
    from guard.welcome import maybe_delete_service

    if bool(await state.sget(context, chat.id, "clean_service", False)):
        if await maybe_delete_service(msg):
            await delete_message(msg)


def register(app):
    # NOTE: PTB only runs the *first* matching handler within a given group
    # for each update. These catch-all message handlers must therefore live
    # in a group *after* the default group 0 (where all CommandHandlers are
    # registered), otherwise they swallow every command before it can run.
    app.add_handler(
        MessageHandler(
            filters.ChatType.GROUPS & (filters.UpdateType.MESSAGE | filters.UpdateType.EDITED_MESSAGE),
            on_group_message,
        ),
        group=10,
    )
    app.add_handler(
        MessageHandler(
            filters.ChatType.GROUPS & (filters.StatusUpdate.NEW_CHAT_MEMBERS | filters.StatusUpdate.LEFT_CHAT_MEMBER),
            on_service_message,
        ),
        group=11,
    )
