import random
import secrets
from datetime import datetime, timedelta, timezone

from telegram import ChatMemberUpdated, Update
from telegram.constants import ChatMemberStatus, ParseMode
from telegram.error import TelegramError
from telegram.ext import (
    CallbackQueryHandler,
    ChatMemberHandler,
    ChatJoinRequestHandler,
    CommandHandler,
    ContextTypes,
)

from guard import state, welcome
from guard.cas import cas_url, is_cas_banned
from guard.i18n import tr
from guard.permissions import admin_only
from guard.utils import (
    ban_user,
    bot_can,
    delete_message,
    fmt_duration,
    get_chat_member,
    is_user_admin,
    kick_user,
    log_event,
    mention,
    mute_user,
    name_of,
    parse_time,
    unmute_user,
    utc_ts,
)

ID_ANCHORS = [
    (datetime(2023, 9, 1, tzinfo=timezone.utc), 5_900_000_000),
    (datetime(2024, 9, 1, tzinfo=timezone.utc), 6_900_000_000),
    (datetime(2025, 9, 1, tzinfo=timezone.utc), 7_750_000_000),
]

TEXT_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
DECOYS = ["🤖 I am a robot", "🍕 Pepperoni", "🚀 Rocket", "🍀 Leaf", "🎲 Dice", "⚡ Zap"]


def est_created(user_id: int) -> datetime | None:
    if user_id < ID_ANCHORS[0][1]:
        return ID_ANCHORS[0][0]
    for i in range(len(ID_ANCHORS) - 1):
        d0, id0 = ID_ANCHORS[i]
        d1, id1 = ID_ANCHORS[i + 1]
        if user_id <= id1:
            frac = (user_id - id0) / (id1 - id0)
            return d0 + (d1 - d0) * frac
    d0, id0 = ID_ANCHORS[-2]
    d1, id1 = ID_ANCHORS[-1]
    slope = (id1 - id0) / (d1 - d0).total_seconds()
    extra = (user_id - id1) / slope
    return d1 + timedelta(seconds=extra)


def is_too_new(user_id: int, hours: int) -> bool:
    if hours <= 0:
        return False
    created = est_created(user_id)
    if created is None:
        return False
    return (datetime.now(timezone.utc) - created) < timedelta(hours=hours)


MATH_OPTIONS = 8
MATH_MAX_ATTEMPTS = 2
MIN_SOLVE_SECONDS = 0.5
DEFAULT_CAPTCHA_TIMEOUT = 30  # 30 seconds verification window

# 10 verification types
VERIFICATION_TYPES = [
    "math_basic",      # 1. Basic addition
    "math_multiply",   # 2. Multiplication
    "math_mixed",      # 3. Mixed operations
    "text_code",       # 4. Text verification
    "button",          # 5. Button click
    "logic",           # 6. Logic puzzle
    "pattern",         # 7. Pattern matching
    "scramble",        # 8. Word scramble
    "sequence",        # 9. Sequence completion
    "emoji",           # 10. Emoji verification
]

LOGIC_PUZZLES = [
    ("If 2+2=4, then 3+3=?", "6"),
    ("What is the capital of France?", "paris"),
    ("Is the sky blue?", "yes"),
    ("How many days in a week?", "7"),
    ("Which color is in the rainbow?", "red|blue|green|yellow"),
]

SEQUENCES = [
    ("1, 2, 3, 4, ?", "5"),
    ("2, 4, 6, 8, ?", "10"),
    ("A, B, C, D, ?", "e"),
    ("10, 20, 30, 40, ?", "50"),
]

WORD_SCRAMBLES = [
    ("tac", "cat"),
    ("gdo", "dog"),
    ("tah", "hat"),
    ("raeb", "bear"),
    ("elma", "male"),
]

PATTERN_QUESTIONS = [
    ("Which is different? 🔴 🔴 🟡 🔴", "🟡|yellow"),
    ("Pick the emoji: 😀 😀 😢 😀", "😢|sad"),
    ("Select the number: 1 1 2 1", "2"),
]

EMOJI_VERIFY = [
    ("Is this a fruit? 🍎", "yes"),
    ("Is this an animal? 🌲", "no"),
    ("Is this happy? 😀", "yes"),
]


async def get_mode(context, chat_id) -> str:
    mode = await state.sget(context, chat_id, "captcha_mode", "math")
    # The old one-click "button" mode was trivially botable; it now means math.
    return "math" if mode == "button" else mode


def _math_problem():
    kind = random.randrange(4)
    if kind == 0:
        a, b = random.randint(11, 49), random.randint(11, 49)
        return f"{a} + {b}", a + b
    if kind == 1:
        a, b = random.randint(3, 12), random.randint(3, 12)
        return f"{a} × {b}", a * b
    if kind == 2:
        a, b, c = random.randint(2, 9), random.randint(2, 9), random.randint(2, 20)
        return f"{a} × {b} + {c}", a * b + c
    a, b = random.randint(20, 60), random.randint(10, 40)
    c = random.randint(2, 19)
    return f"{a} + {b} − {c}", a + b - c


def _math_choices(answer: int) -> list[int]:
    choices = {answer}
    while len(choices) < MATH_OPTIONS:
        cand = answer + random.choice([-1, 1]) * random.randint(1, 12)
        if cand > 0:
            choices.add(cand)
    out = list(choices)
    random.shuffle(out)
    return out


def _logic_problem() -> tuple[str, str]:
    """Generate a logic puzzle (type 6)"""
    q, a = random.choice(LOGIC_PUZZLES)
    return q, a.lower()


def _sequence_problem() -> tuple[str, str]:
    """Generate a sequence completion (type 9)"""
    q, a = random.choice(SEQUENCES)
    return q, a.lower()


def _scramble_problem() -> tuple[str, str]:
    """Generate a word scramble (type 8)"""
    q, a = random.choice(WORD_SCRAMBLES)
    return q, a.lower()


def _pattern_problem() -> tuple[str, str]:
    """Generate a pattern matching question (type 7)"""
    q, a = random.choice(PATTERN_QUESTIONS)
    return q, a.lower()


def _emoji_problem() -> tuple[str, str]:
    """Generate an emoji verification (type 10)"""
    q, a = random.choice(EMOJI_VERIFY)
    return q, a.lower()


def _get_button_choices(correct: str) -> list[str]:
    """Generate 4 button options with the correct answer shuffled in"""
    decoys = random.sample(DECOYS, 3)
    options = [correct] + decoys
    random.shuffle(options)
    return options


def _math_keyboard(choices: list[int], answer: int):
    """Buttons carry only an opaque random token; the answer stays server-side."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    opts: dict[str, bool] = {}
    rows, row = [], []
    for value in choices:
        token = secrets.token_urlsafe(9)
        opts[token] = value == answer
        row.append(InlineKeyboardButton(str(value), callback_data=f"capm:{token}"))
        if len(row) == 4:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(rows), opts


def pending_store(context) -> dict:
    return context.bot_data.setdefault("pending", {})


async def under_attack_until(context, chat_id) -> float:
    return float(await state.sget(context, chat_id, "ua_until", 0))


async def under_attack_active(context, chat_id) -> bool:
    return utc_ts() < await under_attack_until(context, chat_id)


def schedule_timeout(context, chat_id: int, user_id: int, nonce: str, timeout_s: int):
    jq = getattr(context.application, "job_queue", None)
    if jq is None:
        return
    jq.run_once(
        captcha_timeout,
        when=timeout_s,
        name=f"capto:{chat_id}:{user_id}:{nonce}",
        chat_id=chat_id,
        data={"chat_id": chat_id, "user_id": user_id, "nonce": nonce},
    )


def cancel_timeout(context, chat_id: int, user_id: int, nonce: str):
    jq = getattr(context.application, "job_queue", None)
    if jq is None:
        return
    for job in jq.get_jobs_by_name(f"capto:{chat_id}:{user_id}:{nonce}"):
        job.schedule_removal()


async def build_puzzle(context, chat_id: int, mode: str):
    if mode in ("math_basic", "math_multiply", "math_mixed", "math"):
        expr, value = _math_problem()
        question = await tr(context, chat_id, "q_math", expr=expr)
        return question, str(value), _math_choices(value), "math"
    if mode in ("text_code", "text"):
        answer = "".join(secrets.choice(TEXT_CHARS) for _ in range(6))
        spaced = " ".join(answer)
        question = await tr(context, chat_id, "q_text", code=spaced)
        return question, answer.lower(), None, "text"
    if mode == "button":
        correct = "✅ I'm not a robot"
        labels = _get_button_choices(correct)
        return await tr(context, chat_id, "q_press"), correct, labels, "button"
    if mode == "logic":
        q, a = _logic_problem()
        return q, a, None, "logic"
    if mode == "pattern":
        q, a = _pattern_problem()
        return q, a, None, "pattern"
    if mode == "scramble":
        q, a = _scramble_problem()
        return q, a, None, "scramble"
    if mode == "sequence":
        q, a = _sequence_problem()
        return q, a, None, "sequence"
    if mode == "emoji":
        q, a = _emoji_problem()
        return q, a, None, "emoji"
    # Default to math if mode not recognized
    expr, value = _math_problem()
    question = await tr(context, chat_id, "q_math", expr=expr)
    return question, str(value), _math_choices(value), "math"


async def send_captcha(context, chat_id: int, user, mode: str | None = None) -> bool:
    mode = mode or await get_mode(context, chat_id)
    if mode == "button":
        mode = "math"
    if mode not in ("button", "math", "text", "math_basic", "math_multiply", "math_mixed",
                     "text_code", "logic", "pattern", "scramble", "sequence", "emoji"):
        return False
    key = (chat_id, user.id)
    store = pending_store(context)
    if key in store:
        return True

    restricted = False
    if await bot_can(context, chat_id, "can_restrict_members"):
        restricted = await mute_user(context, chat_id, user.id)

    question, answer, labels, puzzle_type = await build_puzzle(context, chat_id, mode)
    nonce = secrets.token_hex(4)
    kb, opts = None, {}
    if puzzle_type == "math":
        kb, opts = _math_keyboard(labels, int(answer))

    # Default timeout changed to 30 seconds
    timeout = int(await state.sget(context, chat_id, "captcha_timeout", DEFAULT_CAPTCHA_TIMEOUT))
    kick = bool(await state.sget(context, chat_id, "captcha_kick", True))
    strict = bool(await state.sget(context, chat_id, "captcha_strict", True))
    can_delete = await bot_can(context, chat_id, "can_delete_messages")
    if not can_delete:
        strict = False
    intro = await tr(context, chat_id, "verify_hi", name=mention(user.id, name_of(user)))
    footer = await tr(context, chat_id, "footer_time", dur=fmt_duration(timeout))
    if kick:
        footer += await tr(context, chat_id, "kick_warn")
    head = intro
    text = f"{intro}\n\n{question}\n\n{footer}"
    if not restricted:
        text += "\n" + await tr(context, chat_id, "warn_no_mute")
    try:
        sent = await context.bot.send_message(chat_id, text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except TelegramError:
        if restricted:
            await unmute_user(context, chat_id, user.id)
        return False
    store[key] = {
        "kind": puzzle_type,
        "mode": mode,
        "name": mention(user.id, name_of(user)),
        "answer": answer,
        "opts": opts,
        "head": head,
        "footer": footer,
        "shown_ts": utc_ts(),
        "nonce": nonce,
        "msg_id": sent.message_id,
        "attempts": 0,
        "restricted": restricted,
        "ts": utc_ts(),
    }
    schedule_timeout(context, chat_id, user.id, nonce, timeout)
    return True


async def handle_join(context, chat_id: int, user) -> bool:
    if user is None or user.is_bot:
        return False
    store = pending_store(context)
    if (chat_id, user.id) in store:
        return True

    if await is_too_new_check(context, chat_id, user.id):
        return True

    if await under_attack_active(context, chat_id):
        ua_mode = await state.sget(context, chat_id, "ua_mode", "kick")
        if ua_mode == "mute":
            await mute_user(context, chat_id, user.id)
            try:
                await context.bot.send_message(
                    chat_id,
                    await tr(context, chat_id, "ua_mute", name=mention(user.id, name_of(user))),
                    parse_mode=ParseMode.HTML,
                )
            except TelegramError:
                pass
        else:
            ok = await kick_user(context, chat_id, user.id)
            if ok:
                try:
                    await context.bot.send_message(
                        chat_id,
                        await tr(context, chat_id, "ua_kick"),
                    )
                except TelegramError:
                    pass
                await log_event(
                    context,
                    f"🛡 <b>Under-attack kick</b>\nChat: <code>{chat_id}</code>\nUser: {mention(user.id, name_of(user))}",
                )
        return True

    mode = await get_mode(context, chat_id)
    if mode == "off":
        return False
    await send_captcha(context, chat_id, user, mode)
    return True


async def is_too_new_check(context, chat_id, user_id: int) -> bool:
    hours = int(await state.sget(context, chat_id, "min_age_hours", 0))
    if not is_too_new(user_id, hours):
        return False
    ok = await ban_user(context, chat_id, user_id)
    if ok:
        try:
            await context.bot.send_message(chat_id, await tr(context, chat_id, "acct_new"))
        except TelegramError:
            pass
        await log_event(
            context,
            f"🚼 <b>New-account ban</b>\nChat: <code>{chat_id}</code>\nUser: {user_id}",
        )
    return ok or True


async def _success(context, chat_id: int, user_id: int):
    store = pending_store(context)
    pend = store.pop((chat_id, user_id), None)
    if not pend:
        return
    cancel_timeout(context, chat_id, user_id, pend["nonce"])
    if pend.get("msg_id"):
        try:
            await context.bot.delete_message(chat_id, pend["msg_id"])
        except TelegramError:
            pass
    if pend.get("restricted"):
        await unmute_user(context, chat_id, user_id)
    member = await get_chat_member(context, chat_id, user_id)
    if member and member.user:
        await welcome.send_welcome(context, chat_id, member.user, after_captcha=True)


async def _fail_remove(context, chat_id: int, user_id: int, reason_key: str):
    store = pending_store(context)
    pend = store.pop((chat_id, user_id), None)
    if not pend:
        return
    cancel_timeout(context, chat_id, user_id, pend["nonce"])
    if pend.get("msg_id"):
        try:
            await context.bot.delete_message(chat_id, pend["msg_id"])
        except TelegramError:
            pass
    kick = bool(await state.sget(context, chat_id, "captcha_kick", True))
    if kick:
        ok = await kick_user(context, chat_id, user_id)
        if ok:
            notice = await tr(context, chat_id, reason_key, name=pend.get("name") or str(user_id))
            try:
                await context.bot.send_message(chat_id, notice, parse_mode=ParseMode.HTML)
            except TelegramError:
                pass
            await log_event(
                context,
                f"🚪 <b>CAPTCHA fail</b> ({reason_key})\nChat: <code>{chat_id}</code>\nUser: <code>{user_id}</code>",
            )
    else:
        if pend.get("restricted"):
            await unmute_user(context, chat_id, user_id)


async def captcha_timeout(context: ContextTypes.DEFAULT_TYPE) -> None:
    data = context.job.data
    chat_id, user_id, nonce = data["chat_id"], data["user_id"], data["nonce"]
    pend = pending_store(context).get((chat_id, user_id))
    if not pend or pend["nonce"] != nonce:
        return
    await _fail_remove(context, chat_id, user_id, "fail_time")


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    token = query.data.split(":", 1)[1] if ":" in query.data else ""
    msg = query.message
    if msg is None:
        await query.answer()
        return
    chat_id, user_id = msg.chat.id, query.from_user.id
    store = pending_store(context)
    pend = store.get((chat_id, user_id))
    if not pend or pend.get("msg_id") != msg.message_id or token not in pend.get("opts", {}):
        owned = pend is None and any(
            k[0] == chat_id and p.get("msg_id") == msg.message_id for k, p in store.items()
        )
        if owned:
            await query.answer(await tr(context, chat_id, "not_you"), show_alert=True)
        else:
            await query.answer()
        return
    too_fast = utc_ts() - float(pend.get("shown_ts", 0)) < MIN_SOLVE_SECONDS
    if pend["opts"][token] and not too_fast:
        await query.answer(await tr(context, chat_id, "verified"))
        await _success(context, chat_id, user_id)
        return
    pend["attempts"] += 1
    if pend["attempts"] >= MATH_MAX_ATTEMPTS:
        await query.answer(await tr(context, chat_id, "wrong_button"))
        await _fail_remove(context, chat_id, user_id, "fail_tries")
        return
    await query.answer(await tr(context, chat_id, "wrong_answer_new"), show_alert=True)
    mode = pend.get("mode", "math")
    question, answer, choices, puzzle_type = await build_puzzle(context, chat_id, mode)
    kb, opts = _math_keyboard(choices, int(answer))
    pend.update(answer=answer, opts=opts, shown_ts=utc_ts())
    try:
        await query.edit_message_text(
            f"{pend.get('head', '')}\n\n{question}\n\n{pend.get('footer', '')}",
            parse_mode=ParseMode.HTML,
            reply_markup=kb,
        )
    except TelegramError:
        pass


async def gate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    msg = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not msg or not user:
        return False
    pend = pending_store(context).get((chat.id, user.id))
    if not pend:
        return False
    kind = pend.get("kind", pend.get("mode"))
    solved = False
    if kind in ("math", "text", "logic", "pattern", "scramble", "sequence", "emoji") and msg.text:
        guess = msg.text.strip().lower().replace(" ", "")
        if kind == "text":
            guess = "".join(c for c in guess if c.isalnum())
            solved = guess == pend["answer"].lower()
        elif kind == "math":
            try:
                solved = str(int(guess)) == pend["answer"]
            except ValueError:
                solved = False
        else:
            # Logic, pattern, scramble, sequence, emoji - simple text matching
            # Support multiple valid answers separated by |
            valid_answers = pend["answer"].lower().split("|")
            solved = any(guess == ans.replace(" ", "") for ans in valid_answers)
    if solved:
        await delete_message(msg)
        await _success(context, chat.id, user.id)
        from telegram.ext import ApplicationHandlerStop

        raise ApplicationHandlerStop()
    strict = bool(await state.sget(context, chat.id, "captcha_strict", True))
    if strict:
        await delete_message(msg)
        from telegram.ext import ApplicationHandlerStop

        raise ApplicationHandlerStop()
    return False


async def cleanup_left(context, chat_id: int, user_id: int) -> None:
    store = pending_store(context)
    pend = store.pop((chat_id, user_id), None)
    if not pend:
        return
    cancel_timeout(context, chat_id, user_id, pend["nonce"])
    if pend.get("msg_id"):
        try:
            await context.bot.delete_message(chat_id, pend["msg_id"])
        except TelegramError:
            pass


def extract_diff(member_update: ChatMemberUpdated):
    old = member_update.old_chat_member
    new = member_update.new_chat_member
    was_in = old.status in (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER) or (
        old.status == ChatMemberStatus.RESTRICTED and getattr(old, "is_member", False)
    )
    now_in = new.status in (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER) or (
        new.status == ChatMemberStatus.RESTRICTED and getattr(new, "is_member", False)
    )
    return was_in, now_in, new


async def on_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    diff = update.chat_member
    if diff is None:
        return
    chat_id = diff.chat.id
    was_in, now_in, new = extract_diff(diff)
    user = new.user
    from guard import antiflood, federation

    if user.is_bot:
        return

    if not was_in and now_in:
        if await federation.fed_banned(context, chat_id, user.id):
            await ban_user(context, chat_id, user.id)
            await log_event(
                context,
                f"⛓ <b>Fed-ban auto</b>\nChat: <code>{chat_id}</code>\nUser: {mention(user.id, name_of(user))}",
            )
            return
        if await is_cas_banned(user.id) and await state.sget(context, chat_id, "cas_enabled", True):
            ok = await ban_user(context, chat_id, user.id)
            if ok:
                try:
                    await context.bot.send_message(
                        chat_id,
                        await tr(
                            context,
                            chat_id,
                            "cas_msg",
                            name=mention(user.id, name_of(user)),
                            url=cas_url(user.id),
                        ),
                        parse_mode=ParseMode.HTML,
                    )
                except TelegramError:
                    pass
                await log_event(
                    context,
                    f"⛔ <b>CAS ban on join</b>\nChat: <code>{chat_id}</code>\nUser: {mention(user.id, name_of(user))}",
                )
            return
        antiflood.register_join(context, chat_id)
        handled = await handle_join(context, chat_id, user)
        if not handled:
            await welcome.send_welcome(context, chat_id, user)
    elif was_in and not now_in:
        await cleanup_left(context, chat_id, user.id)
        await welcome.send_goodbye(context, chat_id, user)


async def on_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    req = update.chat_join_request
    if req is None:
        return
    chat_id = req.chat.id
    user = req.from_user
    from guard import federation

    if await federation.fed_banned(context, chat_id, user.id):
        try:
            await context.bot.decline_chat_join_request(chat_id, user.id)
        except TelegramError:
            pass
        return
    if await state.sget(context, chat_id, "cas_enabled", True) and await is_cas_banned(user.id):
        try:
            await context.bot.decline_chat_join_request(chat_id, user.id)
        except TelegramError:
            pass
        return
    if await get_mode(context, chat_id) == "off":
        try:
            await context.bot.approve_chat_join_request(chat_id, user.id)
        except TelegramError:
            pass
        return
    try:
        await context.bot.approve_chat_join_request(chat_id, user.id)
    except TelegramError:
        pass
    await handle_join(context, chat_id, user)


def fmt_setting_bool(v: bool) -> str:
    return "on" if v else "off"


async def cmd_captcha(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    admin_ok = await is_user_admin(context, chat.id, update.effective_user.id)
    import logging

    logging.getLogger("guard").info(
        "DEBUG /captcha chat_id=%s chat_type=%s user_id=%s admin_ok=%s args=%s",
        chat.id, chat.type, update.effective_user.id, admin_ok, context.args,
    )
    if not admin_ok:
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    args = context.args
    if not args:
        mode = await get_mode(context, chat.id)
        types_list = ", ".join(VERIFICATION_TYPES) + ", off"
        await update.effective_message.reply_text(
            f"Current mode: <code>{mode}</code>\n\nAvailable types:\n{types_list}",
            parse_mode=ParseMode.HTML
        )
        return
    mode = args[0].lower()
    aliases = {"button": "math_basic", "math": "math_basic", "text": "text_code"}
    mode = aliases.get(mode, mode)
    if mode != "off" and mode not in VERIFICATION_TYPES:
        await update.effective_message.reply_text(
            f"Invalid mode. Use: {', '.join(VERIFICATION_TYPES)}, or 'off'"
        )
        return
    await state.sset(context, chat.id, "captcha_mode", mode)
    await update.effective_message.reply_text(
        f"✅ Verification mode set to: <code>{mode}</code>", parse_mode=ParseMode.HTML
    )


async def cmd_cas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    val = (context.args[0].lower() if context.args else "").strip()
    if val not in ("on", "off"):
        cur = bool(await state.sget(context, chat.id, "cas_enabled", True))
        await update.effective_message.reply_text(
            await tr(context, chat.id, "status_is",
                     label="CAS", v=fmt_setting_bool(cur), cmd="/cas on|off"),
            parse_mode=ParseMode.HTML,
        )
        return
    await state.sset(context, chat.id, "cas_enabled", val == "on")
    key2 = "enabled_set" if val == "on" else "disabled_set"
    await update.effective_message.reply_text(await tr(context, chat.id, key2, label="CAS"))


async def cmd_timeout(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    if not context.args:
        cur = int(await state.sget(context, chat.id, "captcha_timeout", DEFAULT_CAPTCHA_TIMEOUT))
        await update.effective_message.reply_text(await tr(context, chat.id, "cap_time_cur", n=cur))
        return
    secs = parse_time(context.args[0])
    if secs is None or secs < 10 or secs > 86400 * 7:
        await update.effective_message.reply_text(await tr(context, chat.id, "cap_time_bad"))
        return
    await state.sset(context, chat.id, "captcha_timeout", secs)
    await update.effective_message.reply_text(
        await tr(context, chat.id, "cap_time_set", dur=fmt_duration(secs))
    )


async def cmd_kick_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    val = (context.args[0].lower() if context.args else "").strip()
    if val not in ("on", "off"):
        cur = bool(await state.sget(context, chat.id, "captcha_kick", True))
        await update.effective_message.reply_text(
            await tr(context, chat.id, "status_is",
                     label=await tr(context, chat.id, "lbl_kick"), v=fmt_setting_bool(cur),
                     cmd="/captchakick on|off"),
            parse_mode=ParseMode.HTML,
        )
        return
    await state.sset(context, chat.id, "captcha_kick", val == "on")
    key2 = "enabled_set" if val == "on" else "disabled_set"
    await update.effective_message.reply_text(
        await tr(context, chat.id, key2, label=await tr(context, chat.id, "lbl_kick"))
    )


async def cmd_strict_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    val = (context.args[0].lower() if context.args else "").strip()
    if val not in ("on", "off"):
        cur = bool(await state.sget(context, chat.id, "captcha_strict", True))
        await update.effective_message.reply_text(
            await tr(context, chat.id, "status_is",
                     label=await tr(context, chat.id, "lbl_strict"), v=fmt_setting_bool(cur),
                     cmd="/captchastrict on|off"),
            parse_mode=ParseMode.HTML,
        )
        return
    await state.sset(context, chat.id, "captcha_strict", val == "on")
    key2 = "enabled_set" if val == "on" else "disabled_set"
    await update.effective_message.reply_text(
        await tr(context, chat.id, key2, label=await tr(context, chat.id, "lbl_strict"))
    )


async def cmd_underattack(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    val = (context.args[0].lower() if context.args else "").strip()
    if val == "off":
        await state.sset(context, chat.id, "ua_until", 0)
        await update.effective_message.reply_text(await tr(context, chat.id, "ua_off"))
        return
    dur = parse_time(context.args[0]) if context.args else 900
    if dur is None:
        dur = 900
    until = utc_ts() + dur
    await state.sset(context, chat.id, "ua_until", until)
    mode = await state.sget(context, chat.id, "ua_mode", "kick")
    await update.effective_message.reply_text(
        await tr(context, chat.id, "ua_on", dur=fmt_duration(dur))
    )
    await log_event(
        context,
        f"🛡 <b>Under-attack ON</b> {fmt_duration(dur)}\nChat: <code>{chat.id}</code>\nBy: {update.effective_user.id}",
    )


async def cmd_minage(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not await is_user_admin(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
        return
    if not context.args or not context.args[0].lstrip("-").isdigit():
        cur = int(await state.sget(context, chat.id, "min_age_hours", 0))
        await update.effective_message.reply_text(await tr(context, chat.id, "minage_cur", n=cur))
        return
    hours = max(0, min(int(context.args[0]), 24 * 365))
    await state.sset(context, chat.id, "min_age_hours", hours)
    if hours:
        await update.effective_message.reply_text(await tr(context, chat.id, "minage_set", n=hours))
    else:
        await update.effective_message.reply_text(await tr(context, chat.id, "minage_off"))


def register(app):
    app.add_handler(CallbackQueryHandler(on_callback, pattern=r"^capm:"))
    app.add_handler(ChatMemberHandler(on_member_update, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(ChatJoinRequestHandler(on_join_request))
    app.add_handler(CommandHandler("captcha", admin_only(cmd_captcha)))
    app.add_handler(CommandHandler("captchatimeout", admin_only(cmd_timeout)))
    app.add_handler(CommandHandler("captchakick", admin_only(cmd_kick_toggle)))
    app.add_handler(CommandHandler("captchastrict", admin_only(cmd_strict_toggle)))
    app.add_handler(CommandHandler("underattack", admin_only(cmd_underattack)))
    app.add_handler(CommandHandler("setminage", admin_only(cmd_minage)))
    app.add_handler(CommandHandler("cas", admin_only(cmd_cas)))
