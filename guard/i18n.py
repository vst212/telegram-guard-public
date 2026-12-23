from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

from guard import state
from guard.utils import fill_template, is_user_admin

LANG_NAMES = {
    "en": "English",
    "zh-hans": "简体中文",
    "zh-hant": "繁體中文",
    "es": "Español",
    "hi": "हिन्दी",
    "ar": "العربية",
    "bn": "বাংলা",
    "pt": "Português",
    "ru": "Русский",
    "ja": "日本語",
    "de": "Deutsch",
    "fr": "Français",
    "id": "Bahasa Indonesia",
    "ko": "한국어",
    "vi": "Tiếng Việt",
    "tr": "Türkçe",
    "it": "Italiano",
    "fa": "فارسی",
    "th": "ไทย",
    "pl": "Polski",
    "uk": "Українська",
}

STRINGS = {
    "btn_add_group": "➕ Add me to a group",
    "group_added": (
        "🛡 <b>Thanks for adding me!</b>\n"
        "Make me an <b>admin</b> with <b>Ban users</b>, <b>Delete messages</b>, "
        "<b>Pin messages</b> and <b>Invite users via link</b>, then send /help or /settings."
    ),
    "group_ready": (
        "✅ <b>Admin rights received — protection is ready.</b>\n"
        "Try /captcha math, /antiflood on, /antiraid on and /cas on. "
        "Use /lang to change language."
    ),
    "admins_only": "Admins only.",
    "target_needed": "Reply to a user or give @username / ID.",
    "cant_mod_admins": "I can't act on admins.",
    "need_restrict": "I need the 'Ban users' right to do that.",
    "no_self_ban": "I'm not going to ban myself!",
    "enabled_set": "{label} enabled.",
    "disabled_set": "{label} disabled.",
    "status_is": "{label}: <b>{v}</b> — use: {cmd}",
    "use_grp": "Use this in a group.",
    "cap_current": "Current CAPTCHA mode: <b>{mode}</b>\nUsage: /captcha math|text|off",
    "cap_bad": "Unknown mode. Use: math, text or off",
    "cap_set": "CAPTCHA set to <b>{mode}</b>.",
    "cap_time_cur": "CAPTCHA timeout: {n}s\nUsage: /captchatimeout 120 (seconds; m/h/d allowed)",
    "cap_time_bad": "Invalid duration (15s – 7d).",
    "cap_time_set": "CAPTCHA timeout set to {dur}.",
    "verify_hi": "{name}, verify to join the chat!",
    "q_add": "What is {a} + {b}?",
    "q_math": "🧮 Solve: <b>{expr} = ?</b>\nTap the correct number below. You have 2 tries.",
    "wrong_answer_new": "Wrong answer. Here is a new question — last try!",
    "q_mul": "What is {a} × {b}?",
    "q_text": "Type this code to verify:\n<b>{code}</b>",
    "q_press": "Press the correct button to prove you're human.",
    "footer_time": "⏳ Time: {dur}. ",
    "kick_warn": "You will be kicked if you fail.",
    "warn_no_mute": "⚠️ I couldn't mute you — please verify anyway.",
    "ua_on": "🛡 Under-attack mode ON for {dur}.\nNew joins will be removed.",
    "ua_off": "Under-attack mode disabled.",
    "ua_kick": "🛡 Under-attack mode active — new joins are being kicked. Please try later.",
    "ua_mute": "🛡 Under-attack mode: {name} muted on join.",
    "fail_time": "🚪 {name} didn't solve the CAPTCHA in time and was removed.",
    "fail_tries": "🚪 {name} failed the CAPTCHA too many times and was removed.",
    "wrong_button": "Wrong button!",
    "not_you": "This CAPTCHA is not for you.",
    "acct_new": "🚼 Account too new — join rejected. (Admins: /setminage 0 to disable.)",
    "minage_cur": "Minimum account age: {n}h (0 = off).\nNote: age is estimated from user-ID heuristics.",
    "minage_set": "Accounts younger than ~{n}h will be rejected on join.",
    "minage_off": "New-account filter disabled.",
    "cas_msg": "⛔ {name} is banned globally (CAS): {url}",
    "muted": "🔇 {name} muted ({dur}).",
    "mute_fail": "Failed to mute.",
    "unmuted": "🔊 Unmuted.",
    "unmute_fail": "Failed (am I admin with rights?)",
    "banned": "🔨 {name} banned {dur}.\nReason: {reason}",
    "ban_fail": "Failed to ban.",
    "unbanned": "✅ Unbanned.",
    "unban_fail": "Failed to unban.",
    "kicked": "👢 Kicked {name}. They can rejoin.",
    "kick_fail": "Failed to kick (need 'Ban users' right).",
    "forever": "forever",
    "tmute_u": "Usage: /tmute @user 1h (m/h/d/w)",
    "tban_u": "Usage: /tban @user 1d (m/h/d/w)",
    "pin_u": "Reply to a message to pin it.",
    "pinned": "📌 Pinned.",
    "pin_fail": "Failed to pin (need 'Pin messages' right).",
    "unpin_all": "Unpinned all.",
    "unpin_fail": "Failed to unpin.",
    "rep_head": "🚨 Report! {name} reported this message.",
    "view_msg": "➡ View message",
    "rep_none": "Reply to a message with /report to report it to admins.",
    "appr_ok": "✅ Approved {name} — exempt from locks, flood, blocklists.",
    "appr_off": "Approval removed.",
    "appr_none": "No approved users.",
    "warned": "⚠️ {name} was warned (<b>{count}/{limit}</b>)\nReason: {reason}",
    "lim_head": "\n\n🚨 Warn limit reached — user has been {extra}",
    "x_banned": "banned 🔨",
    "x_kicked": "kicked 👢",
    "x_muted": "muted {dur} 🔇",
    "x_none": "(no automatic action set)",
    "warn_none": "{name} has no warnings. 🎉",
    "warn_head": "{name}: <b>{count}/{limit}</b> warnings",
    "warn_reset": "Warnings reset.",
    "wl_saved": "✅ Welcome message saved.",
    "gb_saved": "✅ Goodbye message saved.",
    "rules_saved": "✅ Rules saved. Members can view them with /rules",
    "rules_cleared": "Rules cleared.",
    "rules_none": "The admins have not set any rules yet. /setrules",
    "lock_on": "🔒 Locked: {type}",
    "lock_off": "🔓 Unlocked: {type}",
    "lock_bad": "Unknown lock type.",
    "locks_none": "No locks active.",
    "locks_list": "🔒 Currently locked:\n{list}",
    "lock_hit": "🔒 {name}, {type} are locked here.",
    "bl_add": "🚫 Added to blocklist: {word}",
    "bl_rm": "Removed: {word}",
    "fl_saved": "✅ Filter '{kw}' saved. Test it by sending '{kw}'.",
    "fl_upd": "✅ Filter '{kw}' updated.",
    "fl_stopped": "Stopped filter '{kw}'.",
    "fl_none": "No filters here. Use /filter <keyword> <text>",
    "note_saved": "✅ Note #{name} saved. Send #{name} to view.",
    "note_removed": "Note #{name} removed.",
    "notes_none": "No notes. Use /save <name> <text>",
    "raid_hit": "🛡 <b>Raid detected!</b> {n}+ joins in {w}s.\nUnder-attack mode ON for {dur} — new joins will be removed.",
    "flood_m": "🔇 {name} muted {dur} for flooding.",
    "flood_k": "👢 {name} kicked for flooding.",
    "flood_b": "🔨 {name} banned for flooding.",
    "joined_fed": "🔗 This chat joined federation <b>{name}</b>.\nBans there now apply here.",
    "left_fed": "Left federation {name}.",
    "not_in_fed": "Not in a federation.",
    "fed_created": "🏛 Federation created!\nName: {name}\nFed ID: <code>{fid}</code>\n\nJoin chats to it with /joinfed {fid}",
    "fban_done": "⛓ <b>Fedbanned</b> <code>{uid}</code> from {name}\nApplied in {done}/{total} linked chats.\nReason: {reason}",
    "no_fed_ctx": "No federation found for you here. Run this in a linked chat.",
    "start_txt": "🛡 Hi! Add me to a group and make me admin.\nType /help for features, /lang for language.",
    "pick_lang": "🌐 Choose a language:",
    "lang_set": "✅ Language: {lang}",
    "lang_cur": "Current language: <b>{lang}</b>\nPick one below or use /lang",
    "lbl_kick": "Captcha-kick",
    "lbl_strict": "Strict mode",
    "lbl_reports": "Reports",
    "lbl_antiflood": "Antiflood",
    "lbl_antiraid": "Antiraid",
    "lbl_service": "Join/leave service cleanup",
    "lbl_clnwl": "Clean old welcome",
    "lbl_delcmds": "Delete command messages",
    "act_mute": "muted",
    "act_kick": "kicked",
    "act_ban": "banned",
    "verified": "Verified!",
    "lock_usage": "Usage: /lock <type> — Types:\n{types}",
    "locks_list": "🔒 Currently locked:\n{list}",
    "bl_none": "No blocked words. Mode: {mode}. Use /addblocklist",
    "bl_list": "🚫 Blocklist ({n}, action: {mode}):\n{words}",
    "bl_mode_cur": "{cur} • Usage: /blocklistmode delete|warn|mute|kick|ban",
    "bl_mode_set": "/blocklistmode → {v}",
    "fl_list": "🔎 Filters in this chat:\n{kws}",
    "notes_list": "📝 Notes:\n{names}",
    "af_status": "🌊 Antiflood: <b>{v}</b>\n{l} messages in {s}s → {a}\n\n/antiflood on|off\n/setflood 5\n/setfloodtime 5\n/setfloodaction mute|kick|ban",
    "ar_status": "🛡 Antiraid: <b>{v}</b>\n{n} joins in {w}s → under-attack {dur}\n\n/antiraid on|off\n/setraidmax 3\n/setraidwindow 60\n/setraidduration 10m",
    "fi_owner": "Owner:",
    "fi_admins": "Fed admins:",
    "fi_bans": "Banned users:",
    "id_chat": "Chat ID:",
    "id_user": "User ID:",
    "id_you": "Your ID:",
    "info_cas_clean": "✅ clean",
    "info_cas_ban": "⛔ banned globally",
    "info_appr_yes": "yes ⭐",
    "info_appr_no": "no",
    "info_fed_ok": "✅ clean",
    "info_fed_ban": "⛔ banned",
    "info_warns": "Warnings:",
}

EXT = {
    "zh-hans": {
        "admins_only": "仅管理员可用。",
        "target_needed": "请回复某条消息，或提供 @用户名 / 数字 ID。",
        "cant_mod_admins": "我无法对管理员执行此操作。",
        "need_restrict": "我需要“封禁用户”权限才能执行该操作。",
        "no_self_ban": "我可不会封禁我自己！",
        "enabled_set": "{label} 已开启。",
        "disabled_set": "{label} 已关闭。",
        "status_is": "{label}：<b>{v}</b>（on/off）",
        "use_grp": "请在群组中使用。",
        "cap_current": "当前验证码模式：<b>{mode}</b>\n用法：/captcha math|text|off",
        "cap_bad": "未知模式，可选：math、text、off",
        "cap_set": "验证码已设为 <b>{mode}</b>。",
        "cap_time_cur": "验证码超时：{n} 秒\n用法：/captchatimeout 120（支持 m/h/d）",
        "cap_time_bad": "时长无效（15秒 – 7天）。",
        "cap_time_set": "验证码超时已设为 {dur}。",
        "verify_hi": "{name}，请完成验证以加入本群！",
        "q_add": "{a} + {b} = ?",
        "q_mul": "{a} × {b} = ?",
        "q_math": "🧮 请计算：<b>{expr} = ?</b>\n点击下方正确的数字，共 2 次机会。",
        "wrong_answer_new": "答错了，已换一道新题——最后一次机会！",
        "q_text": "请输入以下代码完成验证：\n<b>{code}</b>",
        "q_press": "请点击正确的按钮，证明你是人类。",
        "footer_time": "⏳ 剩余时间：{dur}。",
        "kick_warn": "验证失败将会被移出本群。",
        "warn_no_mute": "⚠️ 我无法禁言你——仍请尽快完成验证。",
        "ua_on": "🛡 应急模式已开启 {dur}。\n期间新加入的成员将被移出。",
        "ua_off": "应急模式已关闭。",
        "ua_kick": "🛡 应急模式生效中——新成员正被自动移出，请稍后再试。",
        "ua_mute": "🛡 应急模式：新成员 {name} 已被禁言。",
        "fail_time": "🚪 {name} 未在规定时间内完成验证，已被移出。",
        "fail_tries": "🚪 {name} 多次验证失败，已被移出。",
        "wrong_button": "按错啦！",
        "not_you": "这条验证不是给你的。",
        "acct_new": "🚼 账号过新，已拒绝加入。（管理员可 /setminage 0 关闭）",
        "minage_cur": "最低账号年龄：{n} 小时（0=关闭）。\n注意：年龄由用户 ID 启发式估算。",
        "minage_set": "注册不足约 {n} 小时的账号将被拒绝加入。",
        "minage_off": "新账号过滤已关闭。",
        "cas_msg": "⛔ {name} 在 CAS 全球反垃圾名单中：{url}",
        "muted": "🔇 {name} 已被禁言（{dur}）。",
        "mute_fail": "禁言失败。",
        "unmuted": "🔊 已解除禁言。",
        "unmute_fail": "操作失败（我是否有管理员权限？）",
        "banned": "🔨 {name} 已被封禁（{dur}）。\n原因：{reason}",
        "ban_fail": "封禁失败。",
        "unbanned": "✅ 已解封。",
        "unban_fail": "解封失败。",
        "kicked": "👢 已移出 {name}，对方可重新加入。",
        "kick_fail": "移出失败（需要“封禁用户”权限）。",
        "forever": "永久",
        "tmute_u": "用法：/tmute @用户 1h（m/h/d/w）",
        "tban_u": "用法：/tban @用户 1d（m/h/d/w）",
        "rep_head": "🚨 举报！{name} 举报了这条消息。",
        "view_msg": "➡ 查看消息",
        "rep_none": "请回复要举报的消息并输入 /report。",
        "appr_ok": "✅ 已信任 {name}——豁免锁区、防刷屏与黑名单。",
        "appr_off": "已取消信任。",
        "warned": "⚠️ 已警告 {name}（<b>{count}/{limit}</b>）\n原因：{reason}",
        "warn_none": "{name} 没有任何警告。🎉",
        "warn_reset": "警告已清零。",
        "lock_hit": "🔒 {name}，本群已锁定：{type}。",
        "locks_none": "当前没有启用的锁。",
        "lock_on": "🔒 已锁定：{type}",
        "lock_off": "🔓 已解锁：{type}",
        "bl_add": "🚫 已加入黑名单：{word}",
        "bl_rm": "已移除：{word}",
        "fl_saved": "✅ 关键词“{kw}”已保存，发送“{kw}”即可触发。",
        "fl_stopped": "已停止关键词“{kw}”。",
        "fl_none": "暂无关键词回复。用法：/filter 关键词 内容",
        "note_saved": "✅ 笔记 #{name} 已保存，发送 #{name} 查看。",
        "note_removed": "笔记 #{name} 已删除。",
        "notes_none": "暂无笔记。用法：/save 名称 内容",
        "raid_hit": "🛡 <b>检测到爆组！</b>{w} 秒内 {n}+ 人加入。\n应急模式开启 {dur}，新加入者将被移出。",
        "flood_m": "🔇 {name} 因刷屏被禁言 {dur}。",
        "flood_k": "👢 {name} 因刷屏被移出。",
        "flood_b": "🔨 {name} 因刷屏被封禁。",
        "joined_fed": "🔗 本群已加入联邦 <b>{name}</b>。\n联邦封禁将同步生效于本群。",
        "left_fed": "已退出联邦 {name}。",
        "not_in_fed": "尚未加入联邦。",
        "fed_created": "🏛 联邦创建成功！\n名称：{name}\n联邦 ID：<code>{fid}</code>\n\n在各群使用 /joinfed {fid} 加入",
        "fban_done": "⛓ 已在联邦 <b>{name}</b> 封禁 <code>{uid}</code>\n已同步到 {done}/{total} 个关联群。\n原因：{reason}",
        "no_fed_ctx": "这里找不到你的联邦，请在关联群内执行。",
        "wl_saved": "✅ 欢迎语已保存。",
        "rules_saved": "✅ 群规已保存，成员可用 /rules 查看。",
        "rules_cleared": "群规已清除。",
        "rules_none": "管理员尚未设置群规。/setrules",
        "start_txt": "🛡 你好！把我加进群组并设为管理员。\n发送 /help 查看功能，/lang 选择语言。",
        "pick_lang": "🌐 请选择语言：",
        "lang_set": "✅ 语言已设为：{lang}",
        "lang_cur": "当前语言：<b>{lang}</b>\n可在下方选择，或使用 /lang",
    },
    "zh-hant": {
        "admins_only": "僅管理員可用。",
        "target_needed": "請回覆某則訊息，或提供 @使用者名稱 / 數字 ID。",
        "cant_mod_admins": "我無法對管理員執行此操作。",
        "need_restrict": "我需要「封鎖使用者」權限才能執行該操作。",
        "no_self_ban": "我不會封鎖我自己！",
        "enabled_set": "{label} 已開啟。",
        "disabled_set": "{label} 已關閉。",
        "status_is": "{label}：<b>{v}</b>（on/off）",
        "use_grp": "請在群組中使用。",
        "cap_current": "目前驗證碼模式：<b>{mode}</b>\n用法：/captcha math|text|off",
        "cap_bad": "未知模式，可選：math、text、off",
        "cap_set": "驗證碼已設為 <b>{mode}</b>。",
        "cap_time_cur": "驗證碼時限：{n} 秒\n用法：/captchatimeout 120（支援 m/h/d）",
        "cap_time_bad": "時長無效（15 秒 – 7 天）。",
        "cap_time_set": "驗證碼時限已設為 {dur}。",
        "verify_hi": "{name}，請完成驗證以加入本群！",
        "q_add": "{a} + {b} = ？",
        "q_math": "🧮 請計算：<b>{expr} = ?</b>\n點選下方正確的數字，共 2 次機會。",
        "wrong_answer_new": "答錯了，已換一道新題——最後一次機會！",
        "q_mul": "{a} × {b} = ？",
        "q_text": "請輸入以下代碼完成驗證：\n<b>{code}</b>",
        "q_press": "請點選正確的按鈕，證明你是人類。",
        "footer_time": "⏳ 剩餘時間：{dur}。",
        "kick_warn": "驗證失敗將會被移出本群。",
        "warn_no_mute": "⚠️ 我無法禁言你——仍請盡快完成驗證。",
        "ua_on": "🛡 緊急模式已開啟 {dur}。\n期間新加入的成員將被移出。",
        "ua_off": "緊急模式已關閉。",
        "ua_kick": "🛡 緊急模式生效中——新成員正被自動移出，請稍後再試。",
        "ua_mute": "🛡 緊急模式：新成員 {name} 已被禁言。",
        "fail_time": "🚪 {name} 未在時限內完成驗證，已被移出。",
        "fail_tries": "🚪 {name} 多次驗證失敗，已被移出。",
        "wrong_button": "按錯囉！",
        "not_you": "這個驗證不是給你的。",
        "acct_new": "🚼 帳號過新，已拒絕加入。（管理員可用 /setminage 0 關閉）",
        "minage_cur": "最低帳號年齡：{n} 小時（0=關閉）。\n注意：年齡由 ID 推算，僅供參考。",
        "minage_set": "註冊未滿約 {n} 小時的帳號將被拒絕加入。",
        "minage_off": "新帳號過濾已關閉。",
        "cas_msg": "⛔ {name} 在 CAS 全球反垃圾名單中：{url}",
        "muted": "🔇 {name} 已被禁言（{dur}）。",
        "mute_fail": "禁言失敗。",
        "unmuted": "🔊 已解除禁言。",
        "unmute_fail": "操作失敗（我是否有管理員權限？）",
        "banned": "🔨 {name} 已被封鎖（{dur}）。\n原因：{reason}",
        "ban_fail": "封鎖失敗。",
        "unbanned": "✅ 已解封。",
        "unban_fail": "解封失敗。",
        "kicked": "👢 已移出 {name}，對方可重新加入。",
        "kick_fail": "移出失敗（需要「封鎖使用者」權限）。",
        "forever": "永久",
        "tmute_u": "用法：/tmute @使用者 1h（m/h/d/w）",
        "tban_u": "用法：/tban @使用者 1d（m/h/d/w）",
        "rep_head": "🚨 回報！{name} 回報了這則訊息。",
        "view_msg": "➡ 檢視訊息",
        "rep_none": "請回覆要回報的訊息並輸入 /report。",
        "appr_ok": "✅ 已信任 {name}——豁免鎖區、防洪與黑名單。",
        "appr_off": "已取消信任。",
        "warned": "⚠️ 已警告 {name}（<b>{count}/{limit}</b>）\n原因：{reason}",
        "warn_none": "{name} 沒有任何警告。🎉",
        "warn_reset": "警告已歸零。",
        "lock_hit": "🔒 {name}，本群已鎖定：{type}。",
        "locks_none": "目前沒有啟用的鎖。",
        "lock_on": "🔒 已鎖定：{type}",
        "lock_off": "🔓 已解鎖：{type}",
        "bl_add": "🚫 已加入黑名單：{word}",
        "bl_rm": "已移除：{word}",
        "fl_saved": "✅ 關鍵字「{kw}」已儲存，傳送「{kw}」即可觸發。",
        "fl_stopped": "已停止關鍵字「{kw}」。",
        "fl_none": "尚無關鍵字回覆。用法：/filter 關鍵字 內容",
        "note_saved": "✅ 筆記 #{name} 已儲存，傳送 #{name} 查看。",
        "note_removed": "筆記 #{name} 已刪除。",
        "notes_none": "尚無筆記。用法：/save 名稱 內容",
        "raid_hit": "🛡 <b>偵測到 raid！</b>{w} 秒內 {n}+ 人加入。\n緊急模式開啟 {dur}，新加入者將被移出。",
        "flood_m": "🔇 {name} 因洗版被禁言 {dur}。",
        "flood_k": "👢 {name} 因洗版被移出。",
        "flood_b": "🔨 {name} 因洗版被封鎖。",
        "joined_fed": "🔗 本群已加入聯盟 <b>{name}</b>。\n聯盟封鎖將同步適用於本群。",
        "left_fed": "已退出聯盟 {name}。",
        "not_in_fed": "尚未加入聯盟。",
        "fed_created": "🏛 聯盟建立成功！\n名稱：{name}\n聯盟 ID：<code>{fid}</code>\n\n在各群使用 /joinfed {fid} 加入",
        "fban_done": "⛓ 已在聯盟 <b>{name}</b> 封鎖 <code>{uid}</code>\n已套用至 {done}/{total} 個連動群。\n原因：{reason}",
        "no_fed_ctx": "這裡找不到你的聯盟，請在連動的群內執行。",
        "wl_saved": "✅ 歡迎詞已儲存。",
        "rules_saved": "✅ 群規已儲存，成員可用 /rules 查看。",
        "rules_cleared": "群規已清除。",
        "rules_none": "管理員尚未設定群規。/setrules",
        "start_txt": "🛡 你好！把我加進群組並設為管理員。\n傳送 /help 查看功能，/lang 選擇語言。",
        "pick_lang": "🌐 請選擇語言：",
        "lang_set": "✅ 語言已設為：{lang}",
        "lang_cur": "目前語言：<b>{lang}</b>\n可在下方選擇，或使用 /lang",
    },
    "es": {
        "admins_only": "Solo administradores.",
        "target_needed": "Responde a un mensaje o indica @usuario / ID.",
        "cant_mod_admins": "No puedo actuar sobre administradores.",
        "need_restrict": "Necesito el permiso «Banear usuarios».",
        "no_self_ban": "¡No voy a banearme a mí mismo!",
        "enabled_set": "{label} activado.",
        "disabled_set": "{label} desactivado.",
        "cap_current": "Modo CAPTCHA actual: <b>{mode}</b>\nUso: /captcha math|text|off",
        "cap_bad": "Modo desconocido. Usa: button, math, text u off",
        "cap_set": "CAPTCHA establecido a <b>{mode}</b>.",
        "cap_time_cur": "Tiempo límite: {n}s\nUso: /captchatimeout 120",
        "cap_time_bad": "Duración inválida (15s – 7d).",
        "cap_time_set": "Tiempo límite del CAPTCHA: {dur}.",
        "verify_hi": "¡{name}, verifica para entrar al chat!",
        "q_add": "¿Cuánto es {a} + {b}?",
        "q_mul": "¿Cuánto es {a} × {b}?",
        "q_text": "Escribe este código para verificar:\n<b>{code}</b>",
        "q_press": "Pulsa el botón correcto para probar que eres humano.",
        "footer_time": "⏳ Tiempo: {dur}. ",
        "kick_warn": "Serás expulsado si fallas.",
        "warn_no_mute": "⚠️ No pude silenciarte — verifica de todos modos.",
        "ua_on": "🛡 Modo bajo ataque ON por {dur}.\nLas nuevas entradas serán expulsadas.",
        "ua_off": "Modo bajo ataque desactivado.",
        "ua_kick": "🛡 Modo bajo ataque activo — se está expulsando a los nuevos. Intenta luego.",
        "ua_mute": "🛡 Modo bajo ataque: {name} silenciado al entrar.",
        "fail_time": "🚪 {name} no resolvió el CAPTCHA a tiempo y fue expulsado.",
        "fail_tries": "🚪 {name} falló el CAPTCHA demasiadas veces y fue expulsado.",
        "wrong_button": "¡Botón incorrecto!",
        "not_you": "Este CAPTCHA no es para ti.",
        "acct_new": "🚼 Cuenta demasiado nueva — ingreso rechazado. (Admins: /setminage 0)",
        "cas_msg": "⛔ {name} está baneado globalmente (CAS): {url}",
        "muted": "🔇 {name} silenciado ({dur}).",
        "unmuted": "🔊 Silencio quitado.",
        "banned": "🔨 {name} baneado {dur}.\nRazón: {reason}",
        "unbanned": "✅ Desbaneado.",
        "kicked": "👢 {name} expulsado. Puede volver a entrar.",
        "forever": "para siempre",
        "warned": "⚠️ {name} fue advertido (<b>{count}/{limit}</b>)\nRazón: {reason}",
        "warn_none": "{name} no tiene advertencias. 🎉",
        "warn_reset": "Advertencias reiniciadas.",
        "lock_hit": "🔒 {name}, aquí está prohibido: {type}.",
        "locks_none": "Sin bloqueos activos.",
        "lock_on": "🔒 Bloqueado: {type}",
        "lock_off": "🔓 Desbloqueado: {type}",
        "bl_add": "🚫 Añadido a la lista negra: {word}",
        "bl_rm": "Eliminado: {word}",
        "fl_saved": "✅ Filtro «{kw}» guardado. Pruébalo enviando «{kw}».",
        "fl_stopped": "Filtro «{kw}» eliminado.",
        "fl_none": "Sin filtros. Usa /filter <palabra> <texto>",
        "note_saved": "✅ Nota #{name} guardada. Envía #{name} para verla.",
        "note_removed": "Nota #{name} eliminada.",
        "notes_none": "Sin notas. Usa /save <nombre> <texto>",
        "raid_hit": "🛡 <b>¡Raid detectado!</b> {n}+ entradas en {w}s.\nModo bajo ataque ON por {dur}.",
        "flood_m": "🔇 {name} silenciado {dur} por flood.",
        "flood_k": "👢 {name} expulsado por flood.",
        "flood_b": "🔨 {name} baneado por flood.",
        "joined_fed": "🔗 Este chat se unió a la federación <b>{name}</b>.\nLos baneos federados aplican aquí.",
        "fed_created": "🏛 ¡Federación creada!\nNombre: {name}\nID: <code>{fid}</code>\n\nÚne chats con /joinfed {fid}",
        "fban_done": "⛓ <b>Fedbaneado</b> <code>{uid}</code> de {name}\nAplicado en {done}/{total} chats.\nRazón: {reason}",
        "wl_saved": "✅ Mensaje de bienvenida guardado.",
        "rules_saved": "✅ Reglas guardadas. Ver con /rules",
        "rules_none": "Los admins aún no fijaron reglas. /setrules",
        "start_txt": "🛡 ¡Hola! Añádeme a un grupo y hazme admin.\n/help para funciones, /lang para idioma.",
        "pick_lang": "🌐 Elige un idioma:",
        "lang_set": "✅ Idioma: {lang}",
        "lang_cur": "Idioma actual: <b>{lang}</b>",
    },
    "hi": {
        "admins_only": "केवल एडमिन के लिए।",
        "target_needed": "किसी संदेश पर रिप्लाई करें या @यूज़रनेम / ID दें।",
        "cant_mod_admins": "मैं एडमिन पर कार्रवाई नहीं कर सकता।",
        "need_restrict": "इसके लिए मुझे 'Ban users' अधिकार चाहिए।",
        "no_self_ban": "मैं खुद को बैन नहीं करूँगा!",
        "enabled_set": "{label} चालू।",
        "disabled_set": "{label} बंद।",
        "cap_current": "वर्तमान CAPTCHA मोड: <b>{mode}</b>\nउपयोग: /captcha math|text|off",
        "cap_bad": "अज्ञात मोड। button, math, text या off चुनें",
        "cap_set": "CAPTCHA <b>{mode}</b> पर सेट।",
        "cap_time_cur": "CAPTCHA समय-सीमा: {n}s\nउपयोग: /captchatimeout 120",
        "cap_time_bad": "अवधि अमान्य (15से – 7दि)।",
        "cap_time_set": "CAPTCHA समय-सीमा {dur}।",
        "verify_hi": "{name}, चैट जॉइन करने के लिए सत्यापन करें!",
        "q_add": "{a} + {b} = ?",
        "q_mul": "{a} × {b} = ?",
        "q_text": "सत्यापन हेतु यह कोड टाइप करें:\n<b>{code}</b>",
        "q_press": "इंसान होने का प्रमाण दें — सही बटन दबाएँ।",
        "footer_time": "⏳ समय: {dur}। ",
        "kick_warn": "फेल होने पर आप निकाल दिए जाएँगे।",
        "warn_no_mute": "⚠️ म्यूट नहीं कर पाया — फिर भी सत्यापन करें।",
        "ua_on": "🛡 अंडर-अटैक मोड {dur} के लिए चालू।\nनए सदस्य हटाए जाएँगे।",
        "ua_off": "अंडर-अटैक मोड बंद।",
        "ua_kick": "🛡 अंडर-अटैक चालू — नए जुड़ने वालों को हटाया जा रहा है। बाद में कोशिश करें।",
        "ua_mute": "🛡 अंडर-अटैक: {name} जॉइन पर म्यूट।",
        "fail_time": "🚪 {name} ने समय पर CAPTCHA हल नहीं किया, निकाला गया।",
        "fail_tries": "🚪 {name} बार-बार फेल हुआ, निकाला गया।",
        "wrong_button": "गलत बटन!",
        "not_you": "यह CAPTCHA आपके लिए नहीं है।",
        "acct_new": "🚼 खाता बहुत नया — प्रवेश अस्वीकृत। (एडमिन: /setminage 0)",
        "cas_msg": "⛔ {name} वैश्विक (CAS) बैन सूची में है: {url}",
        "muted": "🔇 {name} म्यूट ({dur})।",
        "unmuted": "🔊 अनम्यूट।",
        "banned": "🔨 {name} बैन {dur}।\nकारण: {reason}",
        "unbanned": "✅ अनबैन।",
        "kicked": "👢 {name} निकाला गया। दोबारा जुड़ सकते हैं।",
        "forever": "हमेशा के लिए",
        "warned": "⚠️ {name} को चेतावनी (<b>{count}/{limit}</b>)\nकारण: {reason}",
        "warn_none": "{name} की कोई चेतावनी नहीं। 🎉",
        "warn_reset": "चेतावनियाँ रीसेट।",
        "lock_hit": "🔒 {name}, यहाँ {type} प्रतिबंधित है।",
        "locks_none": "कोई लॉक सक्रिय नहीं।",
        "lock_on": "🔒 लॉक: {type}",
        "lock_off": "🔓 अनलॉक: {type}",
        "bl_add": "🚫 ब्लैकलिस्ट में जोड़ा: {word}",
        "bl_rm": "हटाया: {word}",
        "fl_saved": "✅ फ़िल्टर '{kw}' सेव। '{kw}' भेजकर देखें।",
        "fl_stopped": "फ़िल्टर '{kw}' हटा।",
        "fl_none": "कोई फ़िल्टर नहीं। /filter <keyword> <text>",
        "note_saved": "✅ नोट #{name} सेव। देखने के लिए #{name} भेजें।",
        "note_removed": "नोट #{name} हटा।",
        "notes_none": "कोई नोट नहीं। /save <name> <text>",
        "raid_hit": "🛡 <b>रेड पकड़ी गई!</b> {w}s में {n}+ जॉइन।\nअंडर-अटैक {dur} के लिए चालू।",
        "flood_m": "🔇 {name} फ्लड पर {dur} म्यूट।",
        "flood_k": "👢 {name} फ्लड पर निकाला गया।",
        "flood_b": "🔨 {name} फ्लड पर बैन।",
        "joined_fed": "🔗 यह चैट फेडरेशन <b>{name}</b> से जुड़ी।\nवहाँ के बैन यहाँ भी लागू।",
        "fed_created": "🏛 फेडरेशन बनी!\nनाम: {name}\nID: <code>{fid}</code>\n\nचैट जोड़ने हेतु /joinfed {fid}",
        "fban_done": "⛓ <b>फेडबैन</b> <code>{uid}</code> ({name})\n{done}/{total} चैट में लागू।\nकारण: {reason}",
        "wl_saved": "✅ स्वागत संदेश सेव।",
        "rules_saved": "✅ नियम सेव। /rules से देखें।",
        "rules_none": "एडमिन ने अभी नियम नहीं बनाए। /setrules",
        "start_txt": "🛡 नमस्ते! मुझे ग्रुप में जोड़ें और एडमिन बनाएँ।\n/features हेतु /help, भाषा हेतु /lang।",
        "pick_lang": "🌐 भाषा चुनें:",
        "lang_set": "✅ भाषा: {lang}",
        "lang_cur": "वर्तमान भाषा: <b>{lang}</b>",
    },
    "ar": {
        "admins_only": "للمشرفين فقط.",
        "target_needed": "رد على رسالة أو اذكر @المستخدم / المعرّف.",
        "cant_mod_admins": "لا يمكنني اتخاذ إجراء ضد المشرفين.",
        "need_restrict": "أحتاج صلاحية «حظر المستخدمين».",
        "no_self_ban": "لن أحظر نفسي!",
        "enabled_set": "تم تفعيل {label}.",
        "disabled_set": "تم تعطيل {label}.",
        "cap_current": "وضع الكابتشا الحالي: <b>{mode}</b>\nالاستخدام: /captcha math|text|off",
        "cap_bad": "وضع غير معروف. الاستخدام: button أو math أو text أو off",
        "cap_set": "تم ضبط الكابتشا إلى <b>{mode}</b>.",
        "cap_time_cur": "مهلة الكابتشا: {n} ثانية\nالاستخدام: /captchatimeout 120",
        "cap_time_bad": "مدة غير صالحة (15 ثانية – 7 أيام).",
        "cap_time_set": "تم ضبط مهلة الكابتشا إلى {dur}.",
        "verify_hi": "{name}، تحقق لتتمكن من دخول المحادثة!",
        "q_add": "كم يساوي {a} + {b}؟",
        "q_mul": "كم يساوي {a} × {b}؟",
        "q_text": "اكتب هذا الرمز للتحقق:\n<b>{code}</b>",
        "q_press": "اضغط الزر الصحيح لإثبات أنك بشري.",
        "footer_time": "⏳ الوقت: {dur}. ",
        "kick_warn": "سيتم طردك إذا فشلت.",
        "warn_no_mute": "⚠️ لم أتمكن من كتمك — يرجى التحقق على أي حال.",
        "ua_on": "🛡 وضع الهجوم مفعّل لمدة {dur}.\nسيتم طرد المنضمين الجدد.",
        "ua_off": "تم تعطيل وضع الهجوم.",
        "ua_kick": "🛡 وضع الهجوم نشط — يتم طرد المنضمين الجدد. حاول لاحقاً.",
        "ua_mute": "🛡 وضع الهجوم: تم كتم {name} عند الدخول.",
        "fail_time": "🚪 {name} لم يحل الكابتشا في الوقت وتم طرده.",
        "fail_tries": "🚪 {name} فشل في الكابتشا عدة مرات وتم طرده.",
        "wrong_button": "زر خاطئ!",
        "not_you": "هذه الكابتشا ليست لك.",
        "acct_new": "🚼 الحساب جديد جداً — رُفض الانضمام. (للمشرفين: /setminage 0)",
        "cas_msg": "⛔ {name} محظور عالمياً (CAS): {url}",
        "muted": "🔇 تم كتم {name} ({dur}).",
        "unmuted": "🔊 تم فتح الكتم.",
        "banned": "🔨 تم حظر {name} {dur}.\nالسبب: {reason}",
        "unbanned": "✅ تم رفع الحظر.",
        "kicked": "👢 تم طرد {name}. يمكنه العودة.",
        "forever": "للأبد",
        "warned": "⚠️ تم تحذير {name} (<b>{count}/{limit}</b>)\nالسبب: {reason}",
        "warn_none": "{name} ليس لديه تحذيرات. 🎉",
        "warn_reset": "تم تصفير التحذيرات.",
        "lock_hit": "🔒 {name}، هذا النوع ممنوع هنا: {type}.",
        "locks_none": "لا توجد أقفال مفعّلة.",
        "lock_on": "🔒 تم القفل: {type}",
        "lock_off": "🔓 تم فتح القفل: {type}",
        "bl_add": "🚫 أُضيف للقائمة السوداء: {word}",
        "bl_rm": "أُزيل: {word}",
        "fl_saved": "✅ حُفظ الفلتر «{kw}». جرّبه بإرسال «{kw}».",
        "fl_stopped": "توقف فلتر «{kw}».",
        "fl_none": "لا فلاتر. استخدم /filter <كلمة> <نص>",
        "note_saved": "✅ حُفظت الملاحظة #{name}. أرسل #{name} لعرضها.",
        "note_removed": "حُذفت الملاحظة #{name}.",
        "notes_none": "لا ملاحظات. استخدم /save <اسم> <نص>",
        "raid_hit": "🛡 <b>تم كشف هجوم!</b> {n}+ انضمام خلال {w} ثانية.\nوضع الهجوم مفعّل لمدة {dur}.",
        "flood_m": "🔇 تم كتم {name} {dur} بسبب الإزعاج.",
        "flood_k": "👢 طُرد {name} بسبب الإزعاج.",
        "flood_b": "🔨 حُظر {name} بسبب الإزعاج.",
        "joined_fed": "🔗 انضممت هذه المحادثة إلى الاتحاد <b>{name}</b>.\nالحظورات هناك تنطبق هنا.",
        "fed_created": "🏛 أُنشئ الاتحاد!\nالاسم: {name}\nالمعرّف: <code>{fid}</code>\n\nاربط المحادثات بـ /joinfed {fid}",
        "fban_done": "⛓ <b>حظر اتحادي</b> <code>{uid}</code> من {name}\nطُبق في {done}/{total} محادثة.\nالسبب: {reason}",
        "wl_saved": "✅ حُفظت رسالة الترحيب.",
        "rules_saved": "✅ حُفظت القواعد. اعرضها بـ /rules",
        "rules_none": "لم يحدد المشرفون قواعد بعد. /setrules",
        "start_txt": "🛡 مرحباً! أضفني إلى مجموعة واجعلني مشرفاً.\n/help للميزات، /lang للغة.",
        "pick_lang": "🌐 اختر لغة:",
        "lang_set": "✅ اللغة: {lang}",
        "lang_cur": "اللغة الحالية: <b>{lang}</b>",
    },
    "pt": {
        "admins_only": "Somente administradores.",
        "target_needed": "Responda uma mensagem ou indique @usuário / ID.",
        "cant_mod_admins": "Não posso agir contra administradores.",
        "need_restrict": "Preciso do direito «Banir usuários».",
        "no_self_ban": "Não vou me banar!",
        "enabled_set": "{label} ativado.",
        "disabled_set": "{label} desativado.",
        "cap_current": "Modo CAPTCHA atual: <b>{mode}</b>\nUso: /captcha math|text|off",
        "cap_bad": "Modo desconhecido. Use: button, math, text ou off",
        "cap_set": "CAPTCHA definido como <b>{mode}</b>.",
        "cap_time_cur": "Tempo limite: {n}s\nUso: /captchatimeout 120",
        "cap_time_bad": "Duração inválida (15s – 7d).",
        "cap_time_set": "Tempo limite do CAPTCHA: {dur}.",
        "verify_hi": "{name}, verifique-se para entrar no chat!",
        "q_add": "Quanto é {a} + {b}?",
        "q_mul": "Quanto é {a} × {b}?",
        "q_text": "Digite este código para verificar:\n<b>{code}</b>",
        "q_press": "Toque no botão correto para provar que é humano.",
        "footer_time": "⏳ Tempo: {dur}. ",
        "kick_warn": "Você será removido se falhar.",
        "warn_no_mute": "⚠️ Não consegui silenciar você — verifique mesmo assim.",
        "ua_on": "🛡 Modo sob ataque ATIVO por {dur}.\nNovas entradas serão removidas.",
        "ua_off": "Modo sob ataque desativado.",
        "ua_kick": "🛡 Modo sob ataque ativo — novas entradas estão sendo removidas. Tente depois.",
        "ua_mute": "🛡 Modo sob ataque: {name} silenciado ao entrar.",
        "fail_time": "🚪 {name} não resolveu o CAPTCHA a tempo e foi removido.",
        "fail_tries": "🚪 {name} falhou no CAPTCHA muitas vezes e foi removido.",
        "wrong_button": "Botão errado!",
        "not_you": "Este CAPTCHA não é para você.",
        "acct_new": "🚼 Conta muito nova — entrada recusada. (Admins: /setminage 0)",
        "cas_msg": "⛔ {name} está banido globalmente (CAS): {url}",
        "muted": "🔇 {name} silenciado ({dur}).",
        "unmuted": "🔊 Silêncio removido.",
        "banned": "🔨 {name} banido {dur}.\nMotivo: {reason}",
        "unbanned": "✅ Desbanido.",
        "kicked": "👢 {name} removido. Pode retornar.",
        "forever": "para sempre",
        "warned": "⚠️ {name} foi advertido (<b>{count}/{limit}</b>)\nMotivo: {reason}",
        "warn_none": "{name} não tem advertências. 🎉",
        "warn_reset": "Advertências zeradas.",
        "lock_hit": "🔒 {name}, aqui é proibido: {type}.",
        "locks_none": "Nenhum bloqueio ativo.",
        "lock_on": "🔒 Bloqueado: {type}",
        "lock_off": "🔓 Desbloqueado: {type}",
        "bl_add": "🚫 Adicionado à lista negra: {word}",
        "bl_rm": "Removido: {word}",
        "fl_saved": "✅ Filtro «{kw}» salvo. Teste enviando «{kw}».",
        "fl_stopped": "Filtro «{kw}» removido.",
        "fl_none": "Sem filtros. Use /filter <palavra> <texto>",
        "note_saved": "✅ Nota #{name} salva. Envie #{name} para ver.",
        "note_removed": "Nota #{name} removida.",
        "notes_none": "Sem notas. Use /save <nome> <texto>",
        "raid_hit": "🛡 <b>Raid detectado!</b> {n}+ entradas em {w}s.\nModo sob ataque por {dur}.",
        "flood_m": "🔇 {name} silenciado {dur} por flood.",
        "flood_k": "👢 {name} removido por flood.",
        "flood_b": "🔨 {name} banido por flood.",
        "joined_fed": "🔗 Este chat entrou na federação <b>{name}</b>.\nBanimentos federados valem aqui.",
        "fed_created": "🏛 Federação criada!\nNome: {name}\nID: <code>{fid}</code>\n\nVincule chats com /joinfed {fid}",
        "fban_done": "⛓ <b>Fedban</b> <code>{uid}</code> de {name}\nAplicado em {done}/{total} chats.\nMotivo: {reason}",
        "wl_saved": "✅ Mensagem de boas-vindas salva.",
        "rules_saved": "✅ Regras salvas. Veja com /rules",
        "rules_none": "Admins ainda não definiram regras. /setrules",
        "start_txt": "🛡 Olá! Me adicione a um grupo e me torne admin.\n/help para funções, /lang para idioma.",
        "pick_lang": "🌐 Escolha um idioma:",
        "lang_set": "✅ Idioma: {lang}",
        "lang_cur": "Idioma atual: <b>{lang}</b>",
    },
    "ru": {
        "admins_only": "Только для админов.",
        "target_needed": "Ответьте на сообщение или укажите @юзернейм / ID.",
        "cant_mod_admins": "Я не могу применять меры к админам.",
        "need_restrict": "Мне нужно право «Банить участников».",
        "no_self_ban": "Себя я банить не буду!",
        "enabled_set": "{label} включено.",
        "disabled_set": "{label} выключено.",
        "cap_current": "Текущий режим капчи: <b>{mode}</b>\nИспользование: /captcha math|text|off",
        "cap_bad": "Неизвестный режим. Варианты: button, math, text, off",
        "cap_set": "Капча установлена: <b>{mode}</b>.",
        "cap_time_cur": "Таймаут капчи: {n}с\nИспользование: /captchatimeout 120",
        "cap_time_bad": "Неверная длительность (15с – 7д).",
        "cap_time_set": "Таймаут капчи: {dur}.",
        "verify_hi": "{name}, пройдите проверку, чтобы войти в чат!",
        "q_add": "Сколько будет {a} + {b}?",
        "q_mul": "Сколько будет {a} × {b}?",
        "q_text": "Введите этот код для проверки:\n<b>{code}</b>",
        "q_press": "Нажмите правильную кнопку, чтобы доказать, что вы человек.",
        "footer_time": "⏳ Время: {dur}. ",
        "kick_warn": "При провале вас исключат.",
        "warn_no_mute": "⚠️ Не смог вас замутить — всё равно пройдите проверку.",
        "ua_on": "🛡 Режим атаки ВКЛ на {dur}.\nНовые участники будут удаляться.",
        "ua_off": "Режим атаки выключен.",
        "ua_kick": "🛡 Режим атаки активен — новых участников исключают. Попробуйте позже.",
        "ua_mute": "🛡 Режим атаки: {name} замучен при входе.",
        "fail_time": "🚪 {name} не прошёл капчу вовремя и удалён.",
        "fail_tries": "🚪 {name} слишком много раз провалил капчу и удалён.",
        "wrong_button": "Не та кнопка!",
        "not_you": "Эта капча не для вас.",
        "acct_new": "🚼 Слишком новый аккаунт — вход отклонён. (Админам: /setminage 0)",
        "cas_msg": "⛔ {name} в глобальном бан-листе (CAS): {url}",
        "muted": "🔇 {name} в муте ({dur}).",
        "unmuted": "🔊 Мут снят.",
        "banned": "🔨 {name} забанен {dur}.\nПричина: {reason}",
        "unbanned": "✅ Разбанен.",
        "kicked": "👢 {name} кикнут. Может вернуться.",
        "forever": "навсегда",
        "warned": "⚠️ {name} получил предупреждение (<b>{count}/{limit}</b>)\nПричина: {reason}",
        "warn_none": "У {name} нет предупреждений. 🎉",
        "warn_reset": "Предупреждения сброшены.",
        "lock_hit": "🔒 {name}, здесь запрещено: {type}.",
        "locks_none": "Нет активных блокировок.",
        "lock_on": "🔒 Заблокировано: {type}",
        "lock_off": "🔓 Разблокировано: {type}",
        "bl_add": "🚫 Добавлено в блэклист: {word}",
        "bl_rm": "Удалено: {word}",
        "fl_saved": "✅ Фильтр «{kw}» сохранён. Проверьте, отправив «{kw}».",
        "fl_stopped": "Фильтр «{kw}» остановлен.",
        "fl_none": "Фильтров нет. /filter <слово> <текст>",
        "note_saved": "✅ Заметка #{name} сохранена. Отправьте #{name}.",
        "note_removed": "Заметка #{name} удалена.",
        "notes_none": "Заметок нет. /save <имя> <текст>",
        "raid_hit": "🛡 <b>Обнаружен рейд!</b> {n}+ входов за {w}с.\nРежим атаки ВКЛ на {dur}.",
        "flood_m": "🔇 {name} в муте {dur} за флуд.",
        "flood_k": "👢 {name} кикнут за флуд.",
        "flood_b": "🔨 {name} забанен за флуд.",
        "joined_fed": "🔗 Чат присоединился к федерации <b>{name}</b>.\nЕё баны действуют и здесь.",
        "fed_created": "🏛 Федерация создана!\nИмя: {name}\nID: <code>{fid}</code>\n\nПодключайте чаты: /joinfed {fid}",
        "fban_done": "⛓ <b>Федбан</b> <code>{uid}</code> в {name}\nПрименён в {done}/{total} чатах.\nПричина: {reason}",
        "wl_saved": "✅ Приветствие сохранено.",
        "rules_saved": "✅ Правила сохранены. /rules — просмотр.",
        "rules_none": "Админы ещё не задали правила. /setrules",
        "start_txt": "🛡 Привет! Добавь меня в группу и дай админку.\n/help — возможности, /lang — язык.",
        "pick_lang": "🌐 Выберите язык:",
        "lang_set": "✅ Язык: {lang}",
        "lang_cur": "Текущий язык: <b>{lang}</b>",
    },
    "ja": {
        "admins_only": "管理者のみ実行できます。",
        "target_needed": "メッセージに返信するか、@ユーザー名 / ID を指定してください。",
        "cant_mod_admins": "管理者には操作できません。",
        "need_restrict": "「ユーザーを禁止」権限が必要です。",
        "no_self_ban": "自分をBANはしません！",
        "enabled_set": "{label} を有効にしました。",
        "disabled_set": "{label} を無効にしました。",
        "cap_current": "現在のCAPTCHAモード：<b>{mode}</b>\n使い方：/captcha math|text|off",
        "cap_bad": "不明なモードです。button / math / text / off から選択してください",
        "cap_set": "CAPTCHAを <b>{mode}</b> に設定しました。",
        "cap_time_cur": "制限時間：{n}秒\n使い方：/captchatimeout 120",
        "cap_time_bad": "無効な時間です（15秒～7日）。",
        "cap_time_set": "CAPTCHAの制限時間を {dur} に設定しました。",
        "verify_hi": "{name} さん、参加には認証が必要です！",
        "q_add": "{a} ＋ {b} ＝ ？",
        "q_mul": "{a} × {b} ＝ ？",
        "q_text": "このコードを入力して認証してください：\n<b>{code}</b>",
        "q_press": "正しいボタンを押して人間であることを証明してください。",
        "footer_time": "⏳ 残り時間：{dur}。",
        "kick_warn": "失敗すると退出させられます。",
        "warn_no_mute": "⚠️ ミュートできませんでした——なるべく早く認証してください。",
        "ua_on": "🛡 攻撃対策モード {dur} 間オン。新規参加は退出扱いになります。",
        "ua_off": "攻撃対策モードをオフにしました。",
        "ua_kick": "🛡 攻撃対策モード作動中——新規参加を退出させています。後ほどお試しください。",
        "ua_mute": "🛡 攻撃対策モード：参加直後の {name} をミュートしました。",
        "fail_time": "🚪 {name} さんが時間内に認証できず退出させられました。",
        "fail_tries": "🚪 {name} さんは何度も認証に失敗したため退出させられました。",
        "wrong_button": "違うボタンです！",
        "not_you": "この認証はあなた向けではありません。",
        "acct_new": "🚼 アカウントが新しすぎるため参加を拒否しました。(管理者： /setminage 0)",
        "cas_msg": "⛔ {name} はグローバルBANリスト（CAS）登録済み：{url}",
        "muted": "🔇 {name} をミュートしました（{dur}）。",
        "unmuted": "🔊 ミュート解除。",
        "banned": "🔨 {name} をBANしました（{dur}）。\n理由：{reason}",
        "unbanned": "✅ BAN解除。",
        "kicked": "👢 {name} をキックしました。再参加可能です。",
        "forever": "無期限",
        "warned": "⚠️ {name} に警告しました（<b>{count}/{limit}</b>）\n理由：{reason}",
        "warn_none": "{name} さんの警告はありません。🎉",
        "warn_reset": "警告をリセットしました。",
        "lock_hit": "🔒 {name} さん、ここでは {type} は禁止です。",
        "locks_none": "有効なロックはありません。",
        "lock_on": "🔒 ロック：{type}",
        "lock_off": "🔓 解除：{type}",
        "bl_add": "🚫 ブラックリストに追加：{word}",
        "bl_rm": "削除：{word}",
        "fl_saved": "✅ フィルター「{kw}」を保存。「{kw}」と送って試せます。",
        "fl_stopped": "フィルター「{kw}」を停止。",
        "fl_none": "フィルターなし。/filter キーワード 本文",
        "note_saved": "✅ メモ #{name} を保存。#{name} で表示。",
        "note_removed": "メモ #{name} を削除。",
        "notes_none": "メモなし。/save 名前 本文",
        "raid_hit": "🛡 <b>襲撃を検知！</b>{w}秒で {n}+ 人が参加。{dur} 間防御モードオン。",
        "flood_m": "🔇 {name} を連投のため {dur} ミュート。",
        "flood_k": "👢 {name} を連投のためキック。",
        "flood_b": "🔨 {name} を連投のためBAN。",
        "joined_fed": "🔗 このチャットは連合 <b>{name}</b> に加盟しました。連合BANが適用されます。",
        "fed_created": "🏛 連合を作成！\n名前：{name}\nID：<code>{fid}</code>\n\n/joinfed {fid} でチャットを追加",
        "fban_done": "⛓ <b>連合BAN</b> <code>{uid}</code>（{name}）\n{done}/{total} チャットに適用。\n理由：{reason}",
        "wl_saved": "✅ ウェルカムメッセージを保存。",
        "rules_saved": "✅ ルールを保存。/rules で表示。",
        "rules_none": "まだルールが設定されていません。/setrules",
        "start_txt": "🛡 やあ！グループに追加して管理者にしてね。\n/help 機能一覧、/lang 言語変更。",
        "pick_lang": "🌐 言語を選択：",
        "lang_set": "✅ 言語：{lang}",
        "lang_cur": "現在の言語：<b>{lang}</b>",
    },
    "de": {
        "admins_only": "Nur für Admins.",
        "target_needed": "Antworte auf eine Nachricht oder gib @Name / ID an.",
        "cant_mod_admins": "Gegen Admins kann ich nicht vorgehen.",
        "need_restrict": "Ich brauche das Recht „Mitglieder bannen“.",
        "no_self_ban": "Mich selbst banne ich nicht!",
        "enabled_set": "{label} aktiviert.",
        "disabled_set": "{label} deaktiviert.",
        "cap_current": "Aktueller CAPTCHA-Modus: <b>{mode}</b>\nVerwendung: /captcha math|text|off",
        "cap_bad": "Unbekannter Modus. Erlaubt: button, math, text, off",
        "cap_set": "CAPTCHA auf <b>{mode}</b> gesetzt.",
        "cap_time_cur": "Zeitlimit: {n}s\nVerwendung: /captchatimeout 120",
        "cap_time_bad": "Ungültige Dauer (15s – 7T).",
        "cap_time_set": "CAPTCHA-Zeitlimit: {dur}.",
        "verify_hi": "{name}, bestätige dich, um dem Chat beizutreten!",
        "q_add": "Was ist {a} + {b}?",
        "q_mul": "Was ist {a} × {b}?",
        "q_text": "Tippe diesen Code zur Bestätigung:\n<b>{code}</b>",
        "q_press": "Drücke den richtigen Button, um zu beweisen, dass du kein Bot bist.",
        "footer_time": "⏳ Zeit: {dur}. ",
        "kick_warn": "Bei Scheitern wirst du entfernt.",
        "warn_no_mute": "⚠️ Konnte dich nicht stummschalten – bitte trotzdem bestätigen.",
        "ua_on": "🛡 Angriffsmodus AN für {dur}.\nNeue Beitritte werden entfernt.",
        "ua_off": "Angriffsmodus aus.",
        "ua_kick": "🛡 Angriffsmodus aktiv – neue Beitritte werden entfernt. Versuche es später.",
        "ua_mute": "🛡 Angriffsmodus: {name} beim Beitritt stummgeschaltet.",
        "fail_time": "🚪 {name} hat das CAPTCHA nicht rechtzeitig gelöst und wurde entfernt.",
        "fail_tries": "🚪 {name} ist zu oft am CAPTCHA gescheitert und wurde entfernt.",
        "wrong_button": "Falscher Knopf!",
        "not_you": "Dieses CAPTCHA ist nicht für dich.",
        "acct_new": "🚼 Konto zu neu – Beitritt abgelehnt. (Admins: /setminage 0)",
        "cas_msg": "⛔ {name} ist global gesperrt (CAS): {url}",
        "muted": "🔇 {name} stummgeschaltet ({dur}).",
        "unmuted": "🔊 Stummschaltung aufgehoben.",
        "banned": "🔨 {name} gebannt {dur}.\nGrund: {reason}",
        "unbanned": "✅ Entbannt.",
        "kicked": "👢 {name} rausgeworfen. Kann wiederkommen.",
        "forever": "für immer",
        "warned": "⚠️ {name} wurde verwarnt (<b>{count}/{limit}</b>)\nGrund: {reason}",
        "warn_none": "{name} hat keine Verwarnungen. 🎉",
        "warn_reset": "Verwarnungen zurückgesetzt.",
        "lock_hit": "🔒 {name}, hier verboten: {type}.",
        "locks_none": "Keine Sperren aktiv.",
        "lock_on": "🔒 Gesperrt: {type}",
        "lock_off": "🔓 Entsperrt: {type}",
        "bl_add": "🚫 Zur Blacklist hinzugefügt: {word}",
        "bl_rm": "Entfernt: {word}",
        "fl_saved": "✅ Filter „{kw}“ gespeichert. Teste ihn mit „{kw}“.",
        "fl_stopped": "Filter „{kw}“ gestoppt.",
        "fl_none": "Keine Filter. /filter <Wort> <Text>",
        "note_saved": "✅ Notiz #{name} gespeichert. Sende #{name} zum Ansehen.",
        "note_removed": "Notiz #{name} gelöscht.",
        "notes_none": "Keine Notizen. /save <Name> <Text>",
        "raid_hit": "🛡 <b>Angriff erkannt!</b> {n}+ Beitritte in {w}s.\nAngriffsmodus AN für {dur}.",
        "flood_m": "🔇 {name} wegen Flooding {dur} stumm.",
        "flood_k": "👢 {name} wegen Flooding rausgeworfen.",
        "flood_b": "🔨 {name} wegen Flooding gebannt.",
        "joined_fed": "🔗 Dieser Chat ist der Föderation <b>{name}</b> beigetreten.\nDeren Bans gelten hier.",
        "fed_created": "🏛 Föderation erstellt!\nName: {name}\nID: <code>{fid}</code>\n\nChats verbinden: /joinfed {fid}",
        "fban_done": "⛓ <b>Fed-Ban</b> <code>{uid}</code> aus {name}\nAngewandt in {done}/{total} Chats.\nGrund: {reason}",
        "wl_saved": "✅ Willkommensnachricht gespeichert.",
        "rules_saved": "✅ Regeln gespeichert. Ansehen mit /rules",
        "rules_none": "Admins haben noch keine Regeln festgelegt. /setrules",
        "start_txt": "🛡 Hi! Füg mich einer Gruppe hinzu und mach mich zum Admin.\n/help für Funktionen, /lang für Sprache.",
        "pick_lang": "🌐 Sprache wählen:",
        "lang_set": "✅ Sprache: {lang}",
        "lang_cur": "Aktuelle Sprache: <b>{lang}</b>",
    },
    "fr": {
        "admins_only": "Réservé aux admins.",
        "target_needed": "Répondez à un message ou donnez @utilisateur / ID.",
        "cant_mod_admins": "Je ne peux pas agir sur les admins.",
        "need_restrict": "Il me faut le droit « Bannir des membres ».",
        "no_self_ban": "Je ne vais pas me bannir moi-même !",
        "enabled_set": "{label} activé.",
        "disabled_set": "{label} désactivé.",
        "cap_current": "Mode CAPTCHA actuel : <b>{mode}</b>\nUsage : /captcha math|text|off",
        "cap_bad": "Mode inconnu. Choix : button, math, text, off",
        "cap_set": "CAPTCHA réglé sur <b>{mode}</b>.",
        "cap_time_cur": "Délai : {n}s\nUsage : /captchatimeout 120",
        "cap_time_bad": "Durée invalide (15s – 7j).",
        "cap_time_set": "Délai du CAPTCHA : {dur}.",
        "verify_hi": "{name}, vérifie-toi pour rejoindre le salon !",
        "q_add": "Combien font {a} + {b} ?",
        "q_mul": "Combien font {a} × {b} ?",
        "q_text": "Tape ce code pour vérifier :\n<b>{code}</b>",
        "q_press": "Appuie sur le bon bouton pour prouver que tu es humain.",
        "footer_time": "⏳ Temps : {dur}. ",
        "kick_warn": "Tu seras expulsé en cas d'échec.",
        "warn_no_mute": "⚠️ Je n'ai pu te rendre muet — vérifie quand même.",
        "ua_on": "🛡 Mode attaque ON pendant {dur}.\nLes nouveaux arrivants seront expulsés.",
        "ua_off": "Mode attaque désactivé.",
        "ua_kick": "🛡 Mode attaque actif — les nouveaux arrivants sont expulsés. Réessaie plus tard.",
        "ua_mute": "🛡 Mode attaque : {name} rendu muet à l'arrivée.",
        "fail_time": "🚪 {name} n'a pas résolu le CAPTCHA à temps et a été expulsé.",
        "fail_tries": "🚪 {name} a échoué trop souvent au CAPTCHA et a été expulsé.",
        "wrong_button": "Mauvais bouton !",
        "not_you": "Ce CAPTCHA ne t'est pas destiné.",
        "acct_new": "🚼 Compte trop récent — entrée refusée. (Admins : /setminage 0)",
        "cas_msg": "⛔ {name} est banni globalement (CAS) : {url}",
        "muted": "🔇 {name} mis en sourdine ({dur}).",
        "unmuted": "🔊 Sourdine retirée.",
        "banned": "🔨 {name} banni {dur}.\nRaison : {reason}",
        "unbanned": "✅ Débanni.",
        "kicked": "👢 {name} expulsé. Il peut revenir.",
        "forever": "pour toujours",
        "warned": "⚠️ {name} a été averti (<b>{count}/{limit}</b>)\nRaison : {reason}",
        "warn_none": "{name} n'a aucun avertissement. 🎉",
        "warn_reset": "Avertissements réinitialisés.",
        "lock_hit": "🔒 {name}, c'est interdit ici : {type}.",
        "locks_none": "Aucun verrou actif.",
        "lock_on": "🔒 Verrouillé : {type}",
        "lock_off": "🔓 Déverrouillé : {type}",
        "bl_add": "🚫 Ajouté à la liste noire : {word}",
        "bl_rm": "Retiré : {word}",
        "fl_saved": "✅ Filtre « {kw} » enregistré. Teste en envoyant « {kw} ».",
        "fl_stopped": "Filtre « {kw} » arrêté.",
        "fl_none": "Aucun filtre. /filter <mot> <texte>",
        "note_saved": "✅ Note #{name} enregistrée. Envoie #{name} pour la voir.",
        "note_removed": "Note #{name} supprimée.",
        "notes_none": "Aucune note. /save <nom> <texte>",
        "raid_hit": "🛡 <b>Raid détecté !</b> {n}+ arrivées en {w}s.\nMode attaque ON pendant {dur}.",
        "flood_m": "🔇 {name} mis en sourdine {dur} pour spam.",
        "flood_k": "👢 {name} expulsé pour spam.",
        "flood_b": "🔨 {name} banni pour spam.",
        "joined_fed": "🔗 Ce salon a rejoint la fédération <b>{name}</b>.\nSes bans s'appliquent ici.",
        "fed_created": "🏛 Fédération créée !\nNom : {name}\nID : <code>{fid}</code>\n\nReliez des salons via /joinfed {fid}",
        "fban_done": "⛓ <b>Fed-ban</b> <code>{uid}</code> de {name}\nAppliqué dans {done}/{total} salons.\nRaison : {reason}",
        "wl_saved": "✅ Message de bienvenue enregistré.",
        "rules_saved": "✅ Règles enregistrées. Voir avec /rules",
        "rules_none": "Les admins n'ont pas encore défini de règles. /setrules",
        "start_txt": "🛡 Salut ! Ajoute-moi à un groupe et rends-moi admin.\n/help pour les fonctions, /lang pour la langue.",
        "pick_lang": "🌐 Choisis une langue :",
        "lang_set": "✅ Langue : {lang}",
        "lang_cur": "Langue actuelle : <b>{lang}</b>",
    },
    "id": {
        "admins_only": "Khusus admin.",
        "target_needed": "Balas pesan atau sebut @pengguna / ID.",
        "cant_mod_admins": "Saya tidak bisa menindak admin.",
        "need_restrict": "Saya butuh hak 'Ban users'.",
        "no_self_ban": "Saya tidak akan memban diri sendiri!",
        "enabled_set": "{label} diaktifkan.",
        "disabled_set": "{label} dimatikan.",
        "cap_current": "Mode CAPTCHA saat ini: <b>{mode}</b>\nPakai: /captcha math|text|off",
        "cap_bad": "Mode tak dikenal. Pilih: button, math, text, off",
        "cap_set": "CAPTCHA diatur ke <b>{mode}</b>.",
        "cap_time_cur": "Batas waktu: {n}dtk\nPakai: /captchatimeout 120",
        "cap_time_bad": "Durasi tidak valid (15dtk – 7hri).",
        "cap_time_set": "Batas waktu CAPTCHA: {dur}.",
        "verify_hi": "{name}, verifikasi untuk masuk chat!",
        "q_add": "Berapa {a} + {b}?",
        "q_mul": "Berapa {a} × {b}?",
        "q_text": "Ketik kode ini untuk verifikasi:\n<b>{code}</b>",
        "q_press": "Tekan tombol yang benar untuk membuktikan kamu manusia.",
        "footer_time": "⏳ Waktu: {dur}. ",
        "kick_warn": "Kamu akan ditendang jika gagal.",
        "warn_no_mute": "⚠️ Gagal membisukan — tetap mohon verifikasi.",
        "ua_on": "🛡 Mode serangan ON selama {dur}.\nPendaftar baru akan ditendang.",
        "ua_off": "Mode serangan dimatikan.",
        "ua_kick": "🛡 Mode serangan aktif — pendaftar baru sedang ditendang. Coba lagi nanti.",
        "ua_mute": "🛡 Mode serangan: {name} dibisukan saat bergabung.",
        "fail_time": "🚪 {name} tidak menyelesaikan CAPTCHA tepat waktu dan ditendang.",
        "fail_tries": "🚪 {name} terlalu sering gagal CAPTCHA dan ditendang.",
        "wrong_button": "Tombol salah!",
        "not_you": "CAPTCHA ini bukan untukmu.",
        "acct_new": "🚼 Akun terlalu baru — masuk ditolak. (Admin: /setminage 0)",
        "cas_msg": "⛔ {name} terdaftar ban global (CAS): {url}",
        "muted": "🔇 {name} dibisukan ({dur}).",
        "unmuted": "🔊 Bisukan dilepas.",
        "banned": "🔨 {name} dibanned {dur}.\nAlasan: {reason}",
        "unbanned": "✅ Ban dilepas.",
        "kicked": "👢 {name} ditendang. Boleh gabung lagi.",
        "forever": "selamanya",
        "warned": "⚠️ {name} diperingatkan (<b>{count}/{limit}</b>)\nAlasan: {reason}",
        "warn_none": "{name} belum punya peringatan. 🎉",
        "warn_reset": "Peringatan direset.",
        "lock_hit": "🔒 {name}, {type} dilarang di sini.",
        "locks_none": "Tidak ada kunci aktif.",
        "lock_on": "🔒 Dikunci: {type}",
        "lock_off": "🔓 Dibuka: {type}",
        "bl_add": "🚫 Ditambah ke blacklist: {word}",
        "bl_rm": "Dihapus: {word}",
        "fl_saved": "✅ Filter '{kw}' disimpan. Uji dengan mengirim '{kw}'.",
        "fl_stopped": "Filter '{kw}' dihentikan.",
        "fl_none": "Belum ada filter. /filter <kata> <teks>",
        "note_saved": "✅ Catatan #{name} disimpan. Kirim #{name} untuk melihat.",
        "note_removed": "Catatan #{name} dihapus.",
        "notes_none": "Belum ada catatan. /save <nama> <teks>",
        "raid_hit": "🛡 <b>Raid terdeteksi!</b> {n}+ gabung dalam {w}dtk.\nMode serangan ON selama {dur}.",
        "flood_m": "🔇 {name} dibisukan {dur} karena flood.",
        "flood_k": "👢 {name} ditendang karena flood.",
        "flood_b": "🔨 {name} dibanned karena flood.",
        "joined_fed": "🔗 Chat ini bergabung federasi <b>{name}</b>.\nBan federasi berlaku di sini.",
        "fed_created": "🏛 Federasi dibuat!\nNama: {name}\nID: <code>{fid}</code>\n\nHubungkan chat dengan /joinfed {fid}",
        "fban_done": "⛓ <b>Fedban</b> <code>{uid}</code> dari {name}\nDiterapkan di {done}/{total} chat.\nAlasan: {reason}",
        "wl_saved": "✅ Pesan sambutan disimpan.",
        "rules_saved": "✅ Aturan disimpan. Lihat dengan /rules",
        "rules_none": "Admin belum menetapkan aturan. /setrules",
        "start_txt": "🛡 Hai! Tambahkan saya ke grup dan jadikan admin.\n/help untuk fitur, /lang untuk bahasa.",
        "pick_lang": "🌐 Pilih bahasa:",
        "lang_set": "✅ Bahasa: {lang}",
        "lang_cur": "Bahasa saat ini: <b>{lang}</b>",
    },
    "ko": {
        "admins_only": "관리자만 사용할 수 있습니다.",
        "target_needed": "메시지에 답장하거나 @사용자 / ID를 입력하세요.",
        "cant_mod_admins": "관리자에게는 조치할 수 없습니다.",
        "need_restrict": "'구성원 차단' 권한이 필요합니다.",
        "no_self_ban": "저를 차단할 수는 없죠!",
        "enabled_set": "{label} 켜짐.",
        "disabled_set": "{label} 꺼짐.",
        "cap_current": "현재 캡차 모드: <b>{mode}</b>\n사용법: /captcha math|text|off",
        "cap_bad": "알 수 없는 모드입니다. button, math, text, off 중 선택",
        "cap_set": "캡차가 <b>{mode}</b>(으)로 설정되었습니다.",
        "cap_time_cur": "제한 시간: {n}초\n사용법: /captchatimeout 120",
        "cap_time_bad": "잘못된 기간입니다 (15초~7일).",
        "cap_time_set": "캡차 제한 시간이 {dur}(으)로 설정되었습니다.",
        "verify_hi": "{name}님, 참여하려면 인증해 주세요!",
        "q_add": "{a} + {b} = ?",
        "q_mul": "{a} × {b} = ?",
        "q_text": "아래 코드를 입력해 인증하세요:\n<b>{code}</b>",
        "q_press": "올바른 버튼을 눌러 사람임을 인증하세요.",
        "footer_time": "⏳ 남은 시간: {dur}. ",
        "kick_warn": "실패하면 강퇴됩니다.",
        "warn_no_mute": "⚠️ 뮤트하지 못했습니다 — 그래도 인증해 주세요.",
        "ua_on": "🛡 위험 모드 {dur}간 ON. 신규 입장이 차단(강퇴)됩니다.",
        "ua_off": "위험 모드가 꺼졌습니다.",
        "ua_kick": "🛡 위험 모드 작동 중 — 새 입장자를 강퇴 중입니다. 나중에 다시 시도하세요.",
        "ua_mute": "🛡 위험 모드: 새 멤버 {name}님이 뮤트되었습니다.",
        "fail_time": "🚪 {name}님이 제한 시간 내 인증에 실패하여 강퇴되었습니다.",
        "fail_tries": "🚪 {name}님이 인증에 반복 실패하여 강퇴되었습니다.",
        "wrong_button": "잘못된 버튼입니다!",
        "not_you": "이 인증은 당신 것이 아닙니다.",
        "acct_new": "🚼 계정이 너무 새것이라 입장이 거부되었습니다. (관리자: /setminage 0)",
        "cas_msg": "⛔ {name}님은 글로벌(CAS) 차단 목록에 있습니다: {url}",
        "muted": "🔇 {name}님 뮤트({dur}).",
        "unmuted": "🔊 뮤트 해제.",
        "banned": "🔨 {name}님 차단({dur}).\n사유: {reason}",
        "unbanned": "✅ 차단 해제.",
        "kicked": "👢 {name}님 강퇴. 재입장 가능합니다.",
        "forever": "영구",
        "warned": "⚠️ {name}님 경고 (<b>{count}/{limit}</b>)\n사유: {reason}",
        "warn_none": "{name}님은 경고가 없습니다. 🎉",
        "warn_reset": "경고가 초기화되었습니다.",
        "lock_hit": "🔒 {name}님, 여기서는 {type}(이)가 금지입니다.",
        "locks_none": "활성화된 잠금이 없습니다.",
        "lock_on": "🔒 잠금: {type}",
        "lock_off": "🔓 해제: {type}",
        "bl_add": "🚫 블랙리스트 추가: {word}",
        "bl_rm": "제거: {word}",
        "fl_saved": "✅ 필터 '{kw}' 저장. '{kw}' 전송으로 테스트하세요.",
        "fl_stopped": "필터 '{kw}' 중단.",
        "fl_none": "필터 없음. /filter 키워드 내용",
        "note_saved": "✅ 노트 #{name} 저장. #{name} 전송으로 확인.",
        "note_removed": "노트 #{name} 삭제.",
        "notes_none": "노트 없음. /save 이름 내용",
        "raid_hit": "🛡 <b>레이드 감지!</b> {w}초간 {n}+명 입장. {dur}간 위험 모드 ON.",
        "flood_m": "🔇 {name}님 도배로 {dur} 뮤트.",
        "flood_k": "👢 {name}님 도배로 강퇴.",
        "flood_b": "🔨 {name}님 도배로 차단.",
        "joined_fed": "🔗 이 채팅은 연합 <b>{name}</b>에 가입했습니다. 연합 차단이 적용됩니다.",
        "fed_created": "🏛 연합 생성!\n이름: {name}\nID: <code>{fid}</code>\n\n/joinfed {fid} 로 채팅을 연결하세요.",
        "fban_done": "⛓ <b>연합 차단</b> <code>{uid}</code> ({name})\n{done}/{total}개 채팅에 적용.\n사유: {reason}",
        "wl_saved": "✅ 환영 메시지 저장.",
        "rules_saved": "✅ 규칙 저장. /rules 로 확인.",
        "rules_none": "아직 규칙이 없습니다. /setrules",
        "start_txt": "🛡 안녕! 그룹에 날 추가하고 관리자로 만들어 줘.\n/help 기능 보기, /lang 언어 변경.",
        "pick_lang": "🌐 언어 선택:",
        "lang_set": "✅ 언어: {lang}",
        "lang_cur": "현재 언어: <b>{lang}</b>",
    },
    "vi": {
        "admins_only": "Chỉ dành cho quản trị viên.",
        "target_needed": "Trả lời một tin nhắn hoặc đưa @người dùng / ID.",
        "cant_mod_admins": "Tôi không thể xử lý quản trị viên.",
        "need_restrict": "Tôi cần quyền 'Cấm thành viên'.",
        "no_self_ban": "Tôi sẽ không tự cấm bản thân đâu!",
        "enabled_set": "Đã bật: {label}.",
        "disabled_set": "Đã tắt: {label}.",
        "cap_current": "Chế độ CAPTCHA hiện tại: <b>{mode}</b>\nCách dùng: /captcha math|text|off",
        "cap_bad": "Chế độ không rõ. Chọn: button, math, text hoặc off",
        "cap_set": "Đã đặt CAPTCHA thành <b>{mode}</b>.",
        "cap_time_cur": "Thời gian: {n}giây\nCách dùng: /captchatimeout 120",
        "cap_time_bad": "Thời lượng không hợp lệ (15giây – 7ngày).",
        "cap_time_set": "Thời gian CAPTCHA: {dur}.",
        "verify_hi": "{name}, hãy xác minh để vào nhóm!",
        "q_add": "{a} + {b} = ?",
        "q_mul": "{a} × {b} = ?",
        "q_text": "Nhập mã này để xác minh:\n<b>{code}</b>",
        "q_press": "Bấm đúng nút để chứng minh bạn là người thật.",
        "footer_time": "⏳ Thời gian: {dur}. ",
        "kick_warn": "Bạn sẽ bị mời ra nếu thất bại.",
        "warn_no_mute": "⚠️ Không thể im lặng bạn — vẫn hãy xác minh nhé.",
        "ua_on": "🛡 Chế độ chống tấn công ON trong {dur}.\nNgười mới vào sẽ bị mời ra.",
        "ua_off": "Đã tắt chế độ chống tấn công.",
        "ua_kick": "🛡 Chế độ chống tấn công đang chạy — người mới đang bị mời ra. Thử lại sau.",
        "ua_mute": "🛡 Chế độ chống tấn công: {name} bị im lặng khi vào.",
        "fail_time": "🚪 {name} không giải CAPTCHA kịp và đã bị mời ra.",
        "fail_tries": "🚪 {name} thất bại CAPTCHA quá nhiều lần và bị mời ra.",
        "wrong_button": "Sai nút rồi!",
        "not_you": "CAPTCHA này không phải của bạn.",
        "acct_new": "🚼 Tài khoản quá mới — từ chối vào nhóm. (QTV: /setminage 0)",
        "cas_msg": "⛔ {name} đang bị cấm toàn cầu (CAS): {url}",
        "muted": "🔇 Đã im lặng {name} ({dur}).",
        "unmuted": "🔊 Đã bỏ im lặng.",
        "banned": "🔨 Đã cấm {name} {dur}.\nLý do: {reason}",
        "unbanned": "✅ Đã bỏ cấm.",
        "kicked": "👢 Đã mời {name} ra. Có thể quay lại.",
        "forever": "vĩnh viễn",
        "warned": "⚠️ Đã cảnh cáo {name} (<b>{count}/{limit}</b>)\nLý do: {reason}",
        "warn_none": "{name} chưa có cảnh cáo nào. 🎉",
        "warn_reset": "Đã xoá cảnh cáo.",
        "lock_hit": "🔒 {name}, ở đây cấm: {type}.",
        "locks_none": "Không có khoá nào bật.",
        "lock_on": "🔒 Đã khoá: {type}",
        "lock_off": "🔓 Đã mở khoá: {type}",
        "bl_add": "🚫 Đã thêm vào danh sách đen: {word}",
        "bl_rm": "Đã xoá: {word}",
        "fl_saved": "✅ Đã lưu bộ lọc '{kw}'. Thử bằng cách gửi '{kw}'.",
        "fl_stopped": "Đã dừng bộ lọc '{kw}'.",
        "fl_none": "Chưa có bộ lọc. /filter <từ> <nội dung>",
        "note_saved": "✅ Đã lưu ghi chú #{name}. Gửi #{name} để xem.",
        "note_removed": "Đã xoá ghi chú #{name}.",
        "notes_none": "Chưa có ghi chú. /save <tên> <nội dung>",
        "raid_hit": "🛡 <b>Phát hiện raid!</b> {n}+ người vào trong {w}s.\nChống tấn công ON trong {dur}.",
        "flood_m": "🔇 {name} bị im lặng {dur} vì spam.",
        "flood_k": "👢 {name} bị mời ra vì spam.",
        "flood_b": "🔨 {name} bị cấm vì spam.",
        "joined_fed": "🔗 Nhóm này đã liên kết với liên minh <b>{name}</b>. Lệnh cấm liên minh có hiệu lực ở đây.",
        "fed_created": "🏛 Đã tạo liên minh!\nTên: {name}\nID: <code>{fid}</code>\n\nLiên kết nhóm bằng /joinfed {fid}",
        "fban_done": "⛓ <b>Cấm liên minh</b> <code>{uid}</code> khỏi {name}\nÁp dụng tại {done}/{total} nhóm.\nLý do: {reason}",
        "wl_saved": "✅ Đã lưu lời chào mừng.",
        "rules_saved": "✅ Đã lưu nội quy. Xem bằng /rules",
        "rules_none": "QTV chưa đặt nội quy. /setrules",
        "start_txt": "🛡 Chào! Thêm tôi vào nhóm và đặt làm QTV nhé.\n/help xem tính năng, /lang đổi ngôn ngữ.",
        "pick_lang": "🌐 Chọn ngôn ngữ:",
        "lang_set": "✅ Ngôn ngữ: {lang}",
        "lang_cur": "Ngôn ngữ hiện tại: <b>{lang}</b>",
    },
    "tr": {
        "admins_only": "Sadece yöneticiler.",
        "target_needed": "Bir mesajı yanıtlayın veya @kullanıcı / ID verin.",
        "cant_mod_admins": "Yöneticilere işlem yapamam.",
        "need_restrict": "'Üyeleri yasakla' yetkisi gerekiyor.",
        "no_self_ban": "Kendimi yasaklamam!",
        "enabled_set": "{label} açıldı.",
        "disabled_set": "{label} kapatıldı.",
        "cap_current": "Mevcut CAPTCHA modu: <b>{mode}</b>\nKullanım: /captcha math|text|off",
        "cap_bad": "Bilinmeyen mod. Seçenekler: button, math, text, off",
        "cap_set": "CAPTCHA <b>{mode}</b> olarak ayarlandı.",
        "cap_time_cur": "Süre limiti: {n}sn\nKullanım: /captchatimeout 120",
        "cap_time_bad": "Geçersiz süre (15sn – 7gün).",
        "cap_time_set": "CAPTCHA süresi: {dur}.",
        "verify_hi": "{name}, sohbete katılmak için doğrulan!",
        "q_add": "{a} + {b} kaçtır?",
        "q_mul": "{a} × {b} kaçtır?",
        "q_text": "Doğrulamak için bu kodu yaz:\n<b>{code}</b>",
        "q_press": "İnsan olduğunu kanıtlamak için doğru düğmeye bas.",
        "footer_time": "⏳ Süre: {dur}. ",
        "kick_warn": "Başarısız olursan atılırsın.",
        "warn_no_mute": "⚠️ Seni susturamadım — yine de doğrula.",
        "ua_on": "🛡 Saldırı modu {dur} boyunca AÇIK.\nYeni katılanlar atılacak.",
        "ua_off": "Saldırı modu kapatıldı.",
        "ua_kick": "🛡 Saldırı modu aktif — yeni gelenler atılıyor. Sonra tekrar dene.",
        "ua_mute": "🛡 Saldırı modu: {name} giriş yapınca susturuldu.",
        "fail_time": "🚪 {name} CAPTCHA'yı zamanında çözemedi ve atıldı.",
        "fail_tries": "🚪 {name} CAPTCHA'da çok fazla başarısız oldu ve atıldı.",
        "wrong_button": "Yanlış düğme!",
        "not_you": "Bu CAPTCHA senin için değil.",
        "acct_new": "🚼 Hesap çok yeni — katılım reddedildi. (Yöneticiler: /setminage 0)",
        "cas_msg": "⛔ {name} küresel (CAS) yasak listesinde: {url}",
        "muted": "🔇 {name} susturuldu ({dur}).",
        "unmuted": "🔊 Susturma kaldırıldı.",
        "banned": "🔨 {name} yasaklandı {dur}.\nSebep: {reason}",
        "unbanned": "✅ Yasak kaldırıldı.",
        "kicked": "👢 {name} atıldı. Geri gelebilir.",
        "forever": "kalıcı",
        "warned": "⚠️ {name} uyarıldı (<b>{count}/{limit}</b>)\nSebep: {reason}",
        "warn_none": "{name}'in uyarısı yok. 🎉",
        "warn_reset": "Uyarılar sıfırlandı.",
        "lock_hit": "🔒 {name}, burada yasak: {type}.",
        "locks_none": "Aktif kilit yok.",
        "lock_on": "🔒 Kilitlendi: {type}",
        "lock_off": "🔓 Açıldı: {type}",
        "bl_add": "🚫 Kara listeye eklendi: {word}",
        "bl_rm": "Kaldırıldı: {word}",
        "fl_saved": "✅ Filtre '{kw}' kaydedildi. Göndererek test et: '{kw}'.",
        "fl_stopped": "Filtre durduruldu: '{kw}'.",
        "fl_none": "Filtre yok. /filter <kelime> <metin>",
        "note_saved": "✅ Not #{name} kaydedildi. Görmek için #{name} gönder.",
        "note_removed": "Not silindi: #{name}.",
        "notes_none": "Not yok. /save <ad> <metin>",
        "raid_hit": "🛡 <b>Baskın algılandı!</b> {w} sn içinde {n}+ katılım.\nSaldırı modu {dur} boyunca açık.",
        "flood_m": "🔇 {name} flood nedeniyle {dur} susturuldu.",
        "flood_k": "👢 {name} flood nedeniyle atıldı.",
        "flood_b": "🔨 {name} flood nedeniyle yasaklandı.",
        "joined_fed": "🔗 Bu sohbet <b>{name}</b> federasyonuna katıldı.\nFed banları burada da geçerli.",
        "fed_created": "🏛 Federasyon oluşturuldu!\nAd: {name}\nID: <code>{fid}</code>\n\nSohbet bağla: /joinfed {fid}",
        "fban_done": "⛓ <b>Fed-yasak</b> <code>{uid}</code> ({name})\n{done}/{total} sohbette uygulandı.\nSebep: {reason}",
        "wl_saved": "✅ Karşılama mesajı kaydedildi.",
        "rules_saved": "✅ Kurallar kaydedildi. /rules ile gör.",
        "rules_none": "Yöneticiler henüz kural belirtmedi. /setrules",
        "start_txt": "🛡 Selam! Beni gruba ekle ve yönetici yap.\nÖzellikler için /help, dil için /lang.",
        "pick_lang": "🌐 Dil seç:",
        "lang_set": "✅ Dil: {lang}",
        "lang_cur": "Mevcut dil: <b>{lang}</b>",
    },
}


MINI = {
    "it": {
        "admins_only": "Solo amministratori.",
        "target_needed": "Rispondi a un messaggio o indica @utente / ID.",
        "cant_mod_admins": "Non posso agire sugli amministratori.",
        "need_restrict": "Mi serve il permesso «Bandisci utenti».",
        "verify_hi": "{name}, verificati per entrare in chat!",
        "q_add": "Quanto fa {a} + {b}?",
        "q_mul": "Quanto fa {a} × {b}?",
        "q_text": "Scrivi questo codice per verificarti:\n<b>{code}</b>",
        "q_press": "Premi il pulsante giusto per dimostrare che sei umano.",
        "footer_time": "⏳ Tempo: {dur}. ",
        "kick_warn": "Sarai espulso se sbagli.",
        "ua_on": "🛡 Modalità sotto attacco ON per {dur}.\nI nuovi ingressi verranno rimossi.",
        "ua_off": "Modalità sotto attacco disattivata.",
        "fail_time": "🚪 {name} non ha superato il CAPTCHA in tempo ed è stato rimosso.",
        "acct_new": "🚼 Account troppo nuovo — accesso negato. (Admin: /setminage 0)",
        "cas_msg": "⛔ {name} è bannato globalmente (CAS): {url}",
        "start_txt": "🛡 Ciao! Aggiungimi a un gruppo e rendimi admin.\n/help per funzioni, /lang per la lingua.",
        "pick_lang": "🌐 Scegli la lingua:",
        "lang_set": "✅ Lingua: {lang}",
    },
    "fa": {
        "admins_only": "فقط برای مدیران.",
        "target_needed": "به یک پیام ریپلای کنید یا @کاربر / شناسه بدهید.",
        "cant_mod_admins": "نمی‌توانم به مدیران کاری داشته باشم.",
        "need_restrict": "به دسترسی «مسدود کردن کاربران» نیاز دارم.",
        "verify_hi": "{name}، برای ورود تأیید شو!",
        "q_add": "حاصل {a} + {b} چند است؟",
        "q_mul": "حاصل {a} × {b} چند است؟",
        "q_text": "این کد را برای تأیید بنویس:\n<b>{code}</b>",
        "q_press": "برای اثبات انسان بودن، دکمهٔ درست را بزن.",
        "footer_time": "⏳ زمان: {dur}. ",
        "kick_warn": "اگر شکست بخوری اخراج می‌شوی.",
        "ua_on": "🛡 حالت حمله به مدت {dur} فعال شد.\nاعضای جدید حذف می‌شوند.",
        "ua_off": "حالت حمله غیرفعال شد.",
        "fail_time": "🚪 {name} کپچا را در زمان مقرر حل نکرد و حذف شد.",
        "acct_new": "🚼 حساب بیش از حد جدید است — ورود رد شد. (مدیران: /setminage 0)",
        "cas_msg": "⛔ {name} در لیست جهانی CAS است: {url}",
        "start_txt": "🛡 سلام! مرا به گروه اضافه کن و ادمینم کن.\n/help امکانات، /lang زبان.",
        "pick_lang": "🌐 زبان را انتخاب کن:",
        "lang_set": "✅ زبان: {lang}",
    },
    "th": {
        "admins_only": "สำหรับแอดมินเท่านั้น",
        "target_needed": "ตอบกลับข้อความ หรือระบุ @ผู้ใช้ / ID",
        "cant_mod_admins": "ฉันลงมือกับแอดมินไม่ได้",
        "need_restrict": "ฉันต้องการสิทธิ์ 'แบนสมาชิก'",
        "verify_hi": "{name} ยืนยันตัวเพื่อเข้าร่วมแชทก่อนนะ!",
        "q_add": "{a} + {b} เท่ากับเท่าไร?",
        "q_mul": "{a} × {b} เท่ากับเท่าไร?",
        "q_text": "พิมพ์โค้ดนี้เพื่อยืนยัน:\n<b>{code}</b>",
        "q_press": "กดปุ่มที่ถูกต้องเพื่อพิสูจน์ว่าคุณเป็นมนุษย์",
        "footer_time": "⏳ เวลา: {dur} ",
        "kick_warn": "ถ้าไม่ผ่านคุณจะถูกเตะออก",
        "ua_on": "🛡 เปิดโหมดกันโจมตี {dur}\nสมาชิกใหม่จะถูกเตะออก",
        "ua_off": "ปิดโหมดกันโจมตีแล้ว",
        "fail_time": "🚪 {name} แคปช่าไม่ทันเวลา จึงถูกเตะออก",
        "acct_new": "🚼 บัญชีใหม่เกินไป — ปฏิเสธการเข้าร่วม (แอดมิน: /setminage 0)",
        "cas_msg": "⛔ {name} อยู่ในบัญชีแบนสากล (CAS): {url}",
        "start_txt": "🛡 สวัสดี! เพิ่มฉันเข้ากลุ่มและตั้งเป็นแอดมิน\n/help ดูฟีเจอร์ /lang เปลี่ยนภาษา",
        "pick_lang": "🌐 เลือกภาษา:",
        "lang_set": "✅ ภาษา: {lang}",
    },
    "pl": {
        "admins_only": "Tylko dla adminów.",
        "target_needed": "Odpowiedz na wiadomość lub podaj @użytkownika / ID.",
        "cant_mod_admins": "Nie mogę działać wobec adminów.",
        "need_restrict": "Potrzebuję prawa „Zbanuj użytkowników”.",
        "verify_hi": "{name}, zweryfikuj się, aby wejść na czat!",
        "q_add": "Ile to {a} + {b}?",
        "q_mul": "Ile to {a} × {b}?",
        "q_text": "Wpisz ten kod, aby zweryfikować:\n<b>{code}</b>",
        "q_press": "Naciśnij właściwy przycisk, by udowodnić, że jesteś człowiekiem.",
        "footer_time": "⏳ Czas: {dur}. ",
        "kick_warn": "Po porażce zostaniesz wyrzucony.",
        "ua_on": "🛡 Tryb obrony WŁĄCZONY na {dur}.\nNowe dołączenia będą usuwane.",
        "ua_off": "Tryb obrony wyłączony.",
        "fail_time": "🚪 {name} nie rozwiązał CAPTCHA na czas i został usunięty.",
        "acct_new": "🚼 Konto zbyt nowe — odmówiono wejścia. (Admini: /setminage 0)",
        "cas_msg": "⛔ {name} jest globalnie zbanowany (CAS): {url}",
        "start_txt": "🛡 Cześć! Dodaj mnie do grupy i daj admina.\n/help funkcje, /lang język.",
        "pick_lang": "🌐 Wybierz język:",
        "lang_set": "✅ Język: {lang}",
    },
    "uk": {
        "admins_only": "Лише для адмінів.",
        "target_needed": "Дайте відповідь на повідомлення або вкажіть @користувача / ID.",
        "cant_mod_admins": "Я не можу застосовувати дії до адмінів.",
        "need_restrict": "Мені потрібне право «Банити учасників».",
        "verify_hi": "{name}, пройдіть перевірку, щоб увійти до чату!",
        "q_add": "Скільки буде {a} + {b}?",
        "q_mul": "Скільки буде {a} × {b}?",
        "q_text": "Введіть цей код для перевірки:\n<b>{code}</b>",
        "q_press": "Натисніть правильну кнопку, щоб довести, що ви людина.",
        "footer_time": "⏳ Час: {dur}. ",
        "kick_warn": "У разі провалу вас видаллять.",
        "ua_on": "🛡 Режим атаки УВІМК. на {dur}.\nНових учасників видалятимуть.",
        "ua_off": "Режим атаки вимкнено.",
        "fail_time": "🚪 {name} не пройшов капчу вчасно й був видалений.",
        "acct_new": "🚼 Занадто новий акаунт — вхід відхилено. (Адмінам: /setminage 0)",
        "cas_msg": "⛔ {name} у глобальному бан-листі (CAS): {url}",
        "start_txt": "🛡 Привіт! Додай мене до групи та дай адмінку.\n/help — можливості, /lang — мова.",
        "pick_lang": "🌐 Виберіть мову:",
        "lang_set": "✅ Мова: {lang}",
    },
    "bn": {
        "admins_only": "শুধুমাত্র অ্যাডমিনদের জন্য।",
        "target_needed": "কোনো বার্তায় রিপ্লাই করুন বা @ইউজারনেম / ID দিন।",
        "cant_mod_admins": "আমি অ্যাডমিনদের ওপর ব্যবস্থা নিতে পারি না।",
        "need_restrict": "'সদস্য ব্যান' ক্ষমতা আমার দরকার।",
        "verify_hi": "{name}, চ্যাটে যোগ দিতে ভেরিফিকেশন সম্পন্ন করুন!",
        "q_add": "{a} + {b} = ?",
        "q_mul": "{a} × {b} = ?",
        "q_text": "ভেরিফাই করতে এই কোডটি লিখুন:\n<b>{code}</b>",
        "q_press": "মানুষ প্রমাণে সঠিক বাটনে চাপ দিন।",
        "footer_time": "⏳ সময়: {dur}. ",
        "kick_warn": "ব্যর্থ হলে আপনাকে সরিয়ে দেওয়া হবে।",
        "ua_on": "🛡 আন্ডার-অ্যাটাক মোড {dur} চালু।\nনতুন সদস্যরা সরিয়ে দেওয়া হবে।",
        "ua_off": "আন্ডার-অ্যাটাক মোড বন্ধ।",
        "fail_time": "🚪 {name} সময়মতো ক্যাপচা মেলাতে পারেনি, সরিয়ে দেওয়া হয়েছে।",
        "acct_new": "🚼 অ্যাকাউন্ট অতি নতুন — যোগদান বাতিল। (অ্যাডমিন: /setminage 0)",
        "cas_msg": "⛔ {name} বৈশ্বিক (CAS) ব্যান তালিকায় আছে: {url}",
        "start_txt": "🛡 হ্যালো! আমাকে গ্রুপে যোগ করে অ্যাডমিন বানান।\nফিচার দেখতে /help, ভাষার জন্য /lang।",
        "pick_lang": "🌐 ভাষা বেছে নিন:",
        "lang_set": "✅ ভাষা: {lang}",
    },
}

LABELS = {
    "lbl_kick": {"zh-hans": "验证失败踢出", "zh-hant": "驗證失敗踢出", "ja": "認証失敗時キック", "ko": "실패 시 강퇴", "ru": "Кик за провал капчи", "es": "Kick por fallo", "pt": "Kick por falha", "de": "Kick bei Scheitern", "fr": "Expulsion en cas d'échec", "id": "Kick jika gagal", "vi": "Kick khi thất bại", "tr": "Başarısızlıkta atma", "ar": "الطرد عند الفشل", "hi": "फेल पर किक"},
    "lbl_strict": {"zh-hans": "严格模式", "zh-hant": "嚴格模式", "ja": "ストリクトモード", "ko": "스트릭트 모드", "ru": "Строгий режим", "es": "Modo estricto", "pt": "Modo estrito", "de": "Strikter Modus", "fr": "Mode strict", "id": "Mode ketat", "vi": "Chế độ nghiêm ngặt", "tr": "Katı mod", "ar": "الوضع الصارم", "hi": "सख़्त मोड"},
    "lbl_reports": {"zh-hans": "举报功能", "zh-hant": "回報功能", "ja": "通報機能", "ko": "신고 기능", "ru": "Репорты", "es": "Reportes", "pt": "Denúncias", "de": "Meldungen", "fr": "Signalements", "id": "Laporan", "vi": "Báo cáo", "tr": "Bildiriler", "ar": "التقارير", "hi": "रिपोर्ट"},
    "lbl_antiflood": {"zh-hans": "防刷屏", "zh-hant": "防洪", "ja": "アンチフラッド", "ko": "도수 방지", "ru": "Антифлуд", "es": "Antiflood", "pt": "Antiflood", "de": "Antiflood", "fr": "Antiflood", "id": "Antiflood", "vi": "Chống spam", "tr": "Taşma koruması", "ar": "مانع الإزعاج", "hi": "एंटीफ्लड"},
    "lbl_antiraid": {"zh-hans": "防爆组", "zh-hant": "防突襲", "ja": "アンチレイド", "ko": "레이드 방지", "ru": "Антирейд", "es": "Antiraid", "pt": "Antiraid", "de": "Antiraid", "fr": "Antiraid", "id": "Antiraid", "vi": "Chống raid", "tr": "Baskın koruması", "ar": "مانع الهجمات", "hi": "एंटीरेड"},
    "lbl_service": {"zh-hans": "进出群服务消息清理", "zh-hant": "進出群服務訊息清理", "ja": "入退室メッセージ削除", "ko": "입퇴장 메시지 정리", "ru": "Чистка служебных сообщений", "es": "Limpiar mensajes de entrada/salida", "pt": "Limpar msgs de entrada/saída", "de": "Service-Nachrichten löschen", "fr": "Nettoyer messages d'arrivée/départ", "id": "Hapus pesan masuk/keluar", "vi": "Xoá tin hệ thống vào/ra", "tr": "Giriş/çıkış mesajlarını sil", "ar": "حذف رسائل الانضمام/المغادرة", "hi": "जॉइन/लीव संदेश सफ़ाई"},
    "lbl_clnwl": {"zh-hans": "清理旧欢迎语", "zh-hant": "清理舊歡迎詞", "ja": "旧ウェルカム削除", "ko": "이전 환영 메시지 정리", "ru": "Чистка старых приветствий", "es": "Limpiar bienvenida anterior", "pt": "Limpar boas-vindas antigas", "de": "Alte Begrüßung löschen", "fr": "Nettoyer ancien accueil", "id": "Hapus sambutan lama", "vi": "Xoá lời chào cũ", "tr": "Eski karşılamayı sil", "ar": "حذف الترحيب القديم", "hi": "पुराना स्वागत हटाएँ"},
    "lbl_delcmds": {"zh-hans": "删除命令消息", "zh-hant": "刪除指令訊息", "ja": "コマンドメッセージ削除", "ko": "명령어 메시지 삭제", "ru": "Удалять команды", "es": "Borrar mensajes de comando", "pt": "Apagar msgs de comando", "de": "Befehlsnachrichten löschen", "fr": "Supprimer messages de commande", "id": "Hapus pesan perintah", "vi": "Xoá tin lệnh", "tr": "Komut mesajlarını sil", "ar": "حذف رسائل الأوامر", "hi": "कमांड संदेश हटाएँ"},
    "act_mute": {"zh-hans": "禁言", "zh-hant": "禁言", "ja": "ミュート", "ko": "뮤트", "ru": "мучению", "es": "silenciados", "pt": "silenciados", "de": "stummgeschaltet", "fr": "mis en sourdine", "id": "dibisukan", "vi": "bị im lặng", "tr": "susturulur", "ar": "كتم", "hi": "म्यूट"},
    "act_kick": {"zh-hans": "移出", "zh-hant": "移出", "ja": "キック", "ko": "강퇴", "ru": "кику", "es": "expulsados", "pt": "removidos", "de": "rausgeworfen", "fr": "expulsés", "id": "ditendang", "vi": "bị mời ra", "tr": "atılır", "ar": "طرد", "hi": "किक"},
    "act_ban": {"zh-hans": "封禁", "zh-hant": "封鎖", "ja": "BAN", "ko": "차단", "ru": "бану", "es": "baneados", "pt": "banidos", "de": "gebannt", "fr": "bannis", "id": "dibanned", "vi": "bị cấm", "tr": "yasaklanır", "ar": "حظر", "hi": "बैन"},
    "verified": {"zh-hans": "已验证！", "zh-hant": "已驗證！", "ja": "認証完了！", "ko": "인증 완료!", "ru": "Проверка пройдена!", "es": "¡Verificado!", "pt": "Verificado!", "de": "Bestätigt!", "fr": "Vérifié !", "id": "Terverifikasi!", "vi": "Đã xác minh!", "tr": "Doğrulandı!", "ar": "تم التحقق!", "hi": "सत्यापित!", "it": "Verificato!", "pl": "Zweryfikowano!", "uk": "Перевірено!", "th": "ยืนยันแล้ว!", "fa": "تأیید شد!", "bn": "ভেরিফাইড!"},
}


def _merge():
    out = {}
    for lang in LANG_NAMES:
        if lang == "en":
            continue
        merged = dict(STRINGS)
        for key, variants in LABELS.items():
            merged[key] = variants.get(lang) or next(iter(variants.values()))
        merged.update(MINI.get(lang, {}))
        merged.update(EXT.get(lang, {}))
        out[lang] = merged
    return out


TRANSLATIONS = _merge()


def normalize(code: str | None) -> str:
    if not code:
        return "en"
    code = code.lower()
    if code.startswith("zh"):
        if any(x in code for x in ("tw", "hk", "mo", "hant", "hongkong")):
            return "zh-hant"
        return "zh-hans"
    base = code.split("-")[0]
    aliases = {"iw": "he", "in": "id", "fil": "tl"}
    base = aliases.get(base, base)
    return base if base in LANG_NAMES else "en"


async def get_lang(context, chat_id: int, user=None) -> str:
    try:
        val = await state.sget(context, chat_id, "lang", None)
        if val and val in LANG_NAMES:
            return val
    except Exception:
        pass
    if user is not None:
        lang = normalize(getattr(user, "language_code", None))
        if lang != "en":
            return lang
    return "en"


async def tr(context, chat_id: int, key: str, user=None, **kw) -> str:
    try:
        lang = await get_lang(context, chat_id, user)
    except Exception:
        lang = "en"
    table = TRANSLATIONS.get(lang) or STRINGS
    text = table.get(key) or STRINGS.get(key) or key
    return fill_template(text, **kw)


def tr_sync(lang: str, key: str, **kw) -> str:
    table = TRANSLATIONS.get(lang) or STRINGS
    text = table.get(key) or STRINGS.get(key) or key
    return fill_template(text, **kw)


DEFAULT_WELCOME_EN = (
    "👋 Hey {fullname}, welcome to <b>{chatname}</b>!\n"
    "You are member #{count}. Enjoy your stay!"
)
WELCOME_TPL = {
    "zh-hans": "👋 你好 {fullname}，欢迎加入 <b>{chatname}</b>！\n你是第 {count} 位成员，祝玩得开心！",
    "zh-hant": "👋 哈囉 {fullname}，歡迎加入 <b>{chatname}</b>！\n你是第 {count} 位成員，祝玩得愉快！",
    "es": "👋 ¡Hola {fullname}, bienvenido a <b>{chatname}</b>!\nEres el miembro #{count}. ¡Disfruta!",
    "ru": "👋 Привет, {fullname}! Добро пожаловать в <b>{chatname}</b>!\nТы участник №{count}. Приятного общения!",
    "pt": "👋 Olá {fullname}, bem-vindo ao <b>{chatname}</b>!\nVocê é o membro #{count}. Aproveite!",
    "ja": "👋 {fullname} さん、<b>{chatname}</b> へようこそ！\nあなたは {count} 人目のメンバーです。",
    "de": "👋 Hallo {fullname}, willkommen bei <b>{chatname}</b>!\nDu bist Mitglied #{count}. Viel Spaß!",
    "fr": "👋 Salut {fullname}, bienvenue sur <b>{chatname}</b> !\nTu es le membre #{count}. Amuse-toi bien !",
    "id": "👋 Hai {fullname}, selamat datang di <b>{chatname}</b>!\nKamu anggota #{count}. Semoga betah!",
    "ko": "👋 {fullname}님, <b>{chatname}</b>에 오신 것을 환영합니다!\n{count}번째 멤버입니다. 즐거운 시간 보내세요!",
    "vi": "👋 Chào {fullname}, chào mừng đến <b>{chatname}</b>!\nBạn là thành viên #{count}. Chúc vui vẻ!",
    "tr": "👋 Merhaba {fullname}, <b>{chatname}</b>'e hoş geldin!\nSen {count}. üye'sin. İyi eğlenceler!",
    "ar": "👋 أهلاً {fullname}، مرحباً بك في <b>{chatname}</b>!\nأنت العضو رقم #{count}. استمتع!",
    "hi": "👋 नमस्ते {fullname}, <b>{chatname}</b> में स्वागत है!\nआप सदस्य #{count} हैं। मज़े करें!",
}

DEFAULT_GOODBYE_EN = "😢 <b>{fullname}</b> has left {chatname}. Bye!"
GOODBYE_TPL = {
    "zh-hans": "😢 <b>{fullname}</b> 离开了 {chatname}，再见！",
    "zh-hant": "😢 <b>{fullname}</b> 離開了 {chatname}，再見！",
    "es": "😢 <b>{fullname}</b> dejó {chatname}. ¡Adiós!",
    "ru": "😢 <b>{fullname}</b> покинул {chatname}. Пока!",
    "pt": "😢 <b>{fullname}</b> saiu de {chatname}. Tchau!",
    "ja": "😢 <b>{fullname}</b> さんが {chatname} から退出しました。さようなら！",
    "de": "😢 <b>{fullname}</b> hat {chatname} verlassen. Tschüss!",
    "fr": "😢 <b>{fullname}</b> a quitté {chatname}. Au revoir !",
    "id": "😢 <b>{fullname}</b> keluar dari {chatname}. Selamat tinggal!",
    "ko": "😢 <b>{fullname}</b>님이 {chatname}을(를) 떠났습니다. 안녕히 가세요!",
    "vi": "😢 <b>{fullname}</b> đã rời {chatname}. Tạm biệt!",
    "tr": "😢 <b>{fullname}</b>, {chatname} sohbetinden ayrıldı. Hoşça kal!",
    "ar": "😢 غادر <b>{fullname}</b> {chatname}. وداعاً!",
    "hi": "😢 <b>{fullname}</b> ने {chatname} छोड़ दिया। अलविदा!",
}


def default_welcome(lang: str) -> str:
    return WELCOME_TPL.get(lang, DEFAULT_WELCOME_EN)


def default_goodbye(lang: str) -> str:
    return GOODBYE_TPL.get(lang, DEFAULT_GOODBYE_EN)


HELP_SHORT = {
    "en": (
        "🛡 <b>Telegram Guard</b> — quick guide\n"
        "🚪 Join gate: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Flood/raid: /antiflood • /antiraid\n"
        "⚖ Mods: /warn /ban /mute /kick /report /approve\n"
        "🔒 Locks: /lock urls|media|... /locks\n"
        "🚫 Words: /addblocklist /blocklistmode /filter /stop /save #note\n"
        "⛓ Feds: /newfed /joinfed /fban\n"
        "👋 Welcome: /setwelcome /setgoodbye /setrules\n"
        "📊 Stats: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Full command book (English): /helpall"
    ),
    "zh-hans": (
        "🛡 <b>Telegram Guard</b> — 快速指南\n"
        "🚪 入群验证：/captcha button|math|text • /underattack • /setminage\n"
        "🌊 防刷屏/防爆组：/antiflood • /antiraid\n"
        "⚖ 管理：/warn /ban /mute /kick /report /approve\n"
        "🔒 锁区：/lock urls|media|... /locks\n"
        "🚫 词表：/addblocklist /blocklistmode /filter /stop /save #笔记\n"
        "⛓ 联邦：/newfed /joinfed /fban\n"
        "👋 欢迎：/setwelcome /setgoodbye /setrules\n"
        "📊 统计：/stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "完整命令手册（英文）：/helpall"
    ),
    "zh-hant": (
        "🛡 <b>Telegram Guard</b> — 快速指南\n"
        "🚪 入群驗證：/captcha button|math|text • /underattack • /setminage\n"
        "🌊 防洗版/防突襲：/antiflood • /antiraid\n"
        "⚖ 管理：/warn /ban /mute /kick /report /approve\n"
        "🔒 鎖區：/lock urls|media|... /locks\n"
        "🚫 詞表：/addblocklist /blocklistmode /filter /stop /save #筆記\n"
        "⛓ 聯盟：/newfed /joinfed /fban\n"
        "👋 歡迎：/setwelcome /setgoodbye /setrules\n"
        "📊 統計：/stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "完整指令手冊（英文）：/helpall"
    ),
    "es": (
        "🛡 <b>Telegram Guard</b> — guía rápida\n"
        "🚪 Acceso: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Flood/raid: /antiflood • /antiraid\n"
        "⚖ Moderación: /warn /ban /mute /kick /report /approve\n"
        "🔒 Bloqueos: /lock urls|media|... /locks\n"
        "🚫 Palabras: /addblocklist /blocklistmode /filter /stop /save #nota\n"
        "⛓ Fedes: /newfed /joinfed /fban\n"
        "👋 Bienvenida: /setwelcome /setgoodbye /setrules\n"
        "📊 Estadísticas: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Lista completa (inglés): /helpall"
    ),
    "ru": (
        "🛡 <b>Telegram Guard</b> — краткая шпаргалка\n"
        "🚪 Вход: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Флуд/рейд: /antiflood • /antiraid\n"
        "⚖ Модерация: /warn /ban /mute /kick /report /approve\n"
        "🔒 Блокировки: /lock urls|media|... /locks\n"
        "🚫 Слова: /addblocklist /blocklistmode /filter /stop /save #заметка\n"
        "⛓ Федерации: /newfed /joinfed /fban\n"
        "👋 Приветствие: /setwelcome /setgoodbye /setrules\n"
        "📊 Статистика: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Полный список команд (англ.): /helpall"
    ),
    "pt": (
        "🛡 <b>Telegram Guard</b> — guia rápido\n"
        "🚪 Entrada: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Flood/raid: /antiflood • /antiraid\n"
        "⚖ Moderação: /warn /ban /mute /kick /report /approve\n"
        "🔒 Bloqueios: /lock urls|media|... /locks\n"
        "🚫 Palavras: /addblocklist /blocklistmode /filter /stop /save #nota\n"
        "⛓ Federações: /newfed /joinfed /fban\n"
        "👋 Boas-vindas: /setwelcome /setgoodbye /setrules\n"
        "📊 Estatísticas: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Lista completa (inglês): /helpall"
    ),
    "ja": (
        "🛡 <b>Telegram Guard</b> — クイックガイド\n"
        "🚪 入室認証：/captcha button|math|text • /underattack • /setminage\n"
        "🌊 連投・襲撃対策：/antiflood • /antiraid\n"
        "⚖ 管理コマンド：/warn /ban /mute /kick /report /approve\n"
        "🔒 ロック：/lock urls|media|... /locks\n"
        "🚫 ワード：/addblocklist /blocklistmode /filter /stop /save #メモ\n"
        "⛓ 連合：/newfed /joinfed /fban\n"
        "👋 挨拶：/setwelcome /setgoodbye /setrules\n"
        "📊 統計：/stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "全コマンド一覧（英語)：/helpall"
    ),
    "de": (
        "🛡 <b>Telegram Guard</b> — Kurzanleitung\n"
        "🚪 Eintritt: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Flood/Raid: /antiflood • /antiraid\n"
        "⚖ Moderation: /warn /ban /mute /kick /report /approve\n"
        "🔒 Sperren: /lock urls|media|... /locks\n"
        "🚫 Wörter: /addblocklist /blocklistmode /filter /stop /save #notiz\n"
        "⛓ Föderationen: /newfed /joinfed /fban\n"
        "👤 Willkommen: /setwelcome /setgoodbye /setrules\n"
        "📊 Statistik: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Vollständige Liste (Englisch): /helpall"
    ),
    "fr": (
        "🛡 <b>Telegram Guard</b> — guide rapide\n"
        "🚪 Accès : /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Flood/raid : /antiflood • /antiraid\n"
        "⚖ Modération : /warn /ban /mute /kick /report /approve\n"
        "🔒 Verrous : /lock urls|media|... /locks\n"
        "🚫 Mots : /addblocklist /blocklistmode /filter /stop /save #note\n"
        "⛓ Fédérations : /newfed /joinfed /fban\n"
        "👋 Bienvenue : /setwelcome /setgoodbye /setrules\n"
        "📊 Stats : /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Liste complète (anglais) : /helpall"
    ),
    "id": (
        "🛡 <b>Telegram Guard</b> — panduan singkat\n"
        "🚪 Gerbang masuk: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Flood/raid: /antiflood • /antiraid\n"
        "⚖ Moderasi: /warn /ban /mute /kick /report /approve\n"
        "🔒 Kunci: /lock urls|media|... /locks\n"
        "🚫 Kata: /addblocklist /blocklistmode /filter /stop /save #catatan\n"
        "⛓ Federasi: /newfed /joinfed /fban\n"
        "👋 Sambutan: /setwelcome /setgoodbye /setrules\n"
        "📊 Statistik: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Daftar lengkap (Inggris): /helpall"
    ),
    "ko": (
        "🛡 <b>Telegram Guard</b> — 빠른 안내\n"
        "🚪 입장 인증: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 도배/레이드: /antiflood • /antiraid\n"
        "⚖ 관리: /warn /ban /mute /kick /report /approve\n"
        "🔒 잠금: /lock urls|media|... /locks\n"
        "🚫 단어: /addblocklist /blocklistmode /filter /stop /save #노트\n"
        "⛓ 연합: /newfed /joinfed /fban\n"
        "👋 환영: /setwelcome /setgoodbye /setrules\n"
        "📊 통계: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "전체 명령어(영문): /helpall"
    ),
    "vi": (
        "🛡 <b>Telegram Guard</b> — hướng dẫn nhanh\n"
        "🚪 Cửa vào: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Spam/raid: /antiflood • /antiraid\n"
        "⚖ Kiểm duyệt: /warn /ban /mute /kick /report /approve\n"
        "🔒 Khoá: /lock urls|media|... /locks\n"
        "🚫 Từ khoá: /addblocklist /blocklistmode /filter /stop /save #ghichu\n"
        "⛓ Liên minh: /newfed /joinfed /fban\n"
        "👋 Chào mừng: /setwelcome /setgoodbye /setrules\n"
        "📊 Thống kê: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Danh sách đầy đủ (Anh): /helpall"
    ),
    "tr": (
        "🛡 <b>Telegram Guard</b> — hızlı rehber\n"
        "🚪 Giriş kapısı: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 Flood/baskın: /antiflood • /antiraid\n"
        "⚖ Yönetim: /warn /ban /mute /kick /report /approve\n"
        "🔒 Kilitler: /lock urls|media|... /locks\n"
        "🚫 Kelimeler: /addblocklist /blocklistmode /filter /stop /save #not\n"
        "⛓ Federasyon: /newfed /joinfed /fban\n"
        "👋 Karşılama: /setwelcome /setgoodbye /setrules\n"
        "📊 İstatistik: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "Tam liste (İngilizce): /helpall"
    ),
    "ar": (
        "🛡 <b>Telegram Guard</b> — دليل سريع\n"
        "🚪 بوابة الدخول: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 الإزعاج/الهجمات: /antiflood • /antiraid\n"
        "⚖ الإدارة: /warn /ban /mute /kick /report /approve\n"
        "🔒 الأقفال: /lock urls|media|... /locks\n"
        "🚫 الكلمات: /addblocklist /blocklistmode /filter /stop /save #ملاحظة\n"
        "⛓ الاتحادات: /newfed /joinfed /fban\n"
        "👋 الترحيب: /setwelcome /setgoodbye /setrules\n"
        "📊 الإحصاءات: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "القائمة الكاملة (إنجليزي): /helpall"
    ),
    "hi": (
        "🛡 <b>Telegram Guard</b> — त्वरित गाइड\n"
        "🚪 प्रवेश द्वार: /captcha button|math|text • /underattack • /setminage\n"
        "🌊 फ्लड/रेड: /antiflood • /antiraid\n"
        "⚖ मॉडरेशन: /warn /ban /mute /kick /report /approve\n"
        "🔒 लॉक: /lock urls|media|... /locks\n"
        "🚫 शब्द: /addblocklist /blocklistmode /filter /stop /save #नोट\n"
        "⛓ फेडरेशन: /newfed /joinfed /fban\n"
        "👋 स्वागत: /setwelcome /setgoodbye /setrules\n"
        "📊 आँकड़े: /stats /top /me\n"
        "ℹ /info /id /ping /settings /lang\n"
        "पूरी सूची (अंग्रेज़ी): /helpall"
    ),
}

HELP_FULL_EN = """🛡 <b>Telegram Guard</b> — all-in-one group protection
Inspired by Rose + Shieldy + Combot.

<b>🚪 Join guard</b>
/captcha math|text|off — join CAPTCHA mode
/captchatimeout 180 — seconds to solve
/captchakick on|off — kick users who fail
/captchastrict on|off — delete messages until verified
/underattack [10m] | /underattack off — raid shield
/setminage 24 — reject brand-new accounts (approximate)

<b>🌊 Flood &amp; raid</b>
/antiflood on|off • /setflood 5 • /setfloodtime 5 • /setfloodaction mute|kick|ban
/antiraid on|off • /setraidmax 3 • /setraidwindow 60 • /setraidduration 10m

<b>⚖ Moderation</b>
/warn /dwarn /warns /resetwarns • /warnlimit 3 • /warnaction ban|kick|mute|none
/ban /tban 1d /unban /mute /tmute 1h /unmute /kick
/pin /unpin
/report (or @admins) • /reports on|off
/approve /disapprove /approvals

<b>🔒 Locks</b>
/lock &lt;type&gt; /unlock &lt;type&gt; /locks
Types: urls, invitelinks, forwards, stickers, gifs, videos, videonotes,
photos, documents, audio, voice, media, commands, anonchannel, all

<b>🚫 Blocklists</b>
/addblocklist word /rmblocklist word /blocklists
/blocklistmode delete|warn|mute|kick|ban

<b>🔎 Filters &amp; notes</b>
/filter keyword text /stop keyword /filters
/save name text /clear name /notes /get name or #name

<b>⛓ Federations</b>
/newfed name /fedinfo /joinfed id /leavefed
/fban @user reason /unfban /fbans /fpromote /fdemote /delfed confirm

<b>👋 Welcome &amp; cleanup</b>
/setwelcome /welcome on|off /resetwelcome
/setgoodbye /goodbye on|off /resetgoodbye
/rules /setrules /clearrules
/cleanservice on|off /cleanwelcome on|off /delcmds on|off

<b>📊 Stats</b>
/stats • /top • /me

<b>ℹ Misc</b>
/cas on|off — Combot Anti-Spam global list
/info [@user] /id /ping /settings /lang

Placeholders for welcome/goodbye/filters/notes:
{first} {last} {fullname} {username} {id} {chatname} {count}
Buttons in texts: [Text](buttonurl://https://example.com)
"""


async def current_lang(context, chat_id: int, user=None) -> str:
    return await get_lang(context, chat_id, user)


async def cmd_lang(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    user = update.effective_user
    lang = await get_lang(context, chat.id, user)
    if chat.type != "private":
        if not await is_user_admin(context, chat.id, user.id):
            await update.effective_message.reply_text(await tr(context, chat.id, "admins_only"))
            return
    rows = []
    buttons = [InlineKeyboardButton(LANG_NAMES[code], callback_data=f"setlang:{code}") for code in LANG_NAMES]
    for i in range(0, len(buttons), 2):
        rows.append(buttons[i : i + 2])
    cur = LANG_NAMES.get(lang, "English")
    text = await tr(context, chat.id, "lang_cur", lang=cur) if lang != "en" else \
        f"Current language: <b>English</b>\nPick one below or use /lang"
    await update.effective_message.reply_text(
        text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows)
    )


async def on_setlang(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    code = query.data.split(":", 1)[1]
    if code not in LANG_NAMES:
        await query.answer()
        return
    chat = update.effective_chat
    if chat.type != "private":
        if not await is_user_admin(context, chat.id, query.from_user.id):
            await query.answer(await tr(context, chat.id, "admins_only"), show_alert=True)
            return
    await state.sset(context, chat.id, "lang", code)
    name = LANG_NAMES[code]
    await query.answer(f"✅ {name}")
    try:
        await query.edit_message_text(
            await tr(context, chat.id, "lang_set", lang=name), parse_mode=ParseMode.HTML
        )
    except TelegramError:
        pass


def register(app):
    app.add_handler(CommandHandler(["lang", "language"], cmd_lang))
    app.add_handler(CallbackQueryHandler(on_setlang, pattern=r"^setlang:"))
