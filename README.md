# 🛡 Telegram Guard (Public Edition)

A **free, open-source, public Telegram group-protection bot** that any group
admin can use. It combines the best of **MissRose** (locks / filters /
federations), **Shieldy** (CAPTCHA gate, under-attack, strict new-user mode)
and **Combot** (CAS global spam list, stats dashboard data) — all in one
multi-tenant bot with **no paid tiers and no global owner**.

Built with Python 3.11+, [python-telegram-bot 21/22](https://docs.python-telegram-bot.org)
and SQLite. Each group's settings, filters, notes, warnings and stats are
isolated by Telegram `chat_id` in one SQLite database.

> **Public by design:** this fork removes the private edition's global
> `OWNER_ID` / `SUDO_IDS` admin bypass. Inside a group, the only people who can
> configure it are that group's own Telegram admins. Anyone can add the bot to
> their own group and use every feature for free.

---

## ➕ Use the public bot

1. Open the bot and press **“➕ Add me to a group”** (or use
   `https://t.me/YourBotUsername?startgroup=true` after you deploy it).
2. Promote it to **Administrator** with at least:
   * **Ban users** (mute / kick / ban / CAPTCHA)
   * **Delete messages** (locks, blocklists, strict CAPTCHA)
   * **Pin messages** (for `/pin`)
   * **Invite users via link** (approve join requests)
3. Send `/captcha math`, `/antiflood on`, `/antiraid on`, `/cas on`.
4. Use `/lang` to choose from **21 languages** (简体中文 and 繁體中文 included).

To let the bot read every group message (strict CAPTCHA gate, flood checks,
filters), either make it an **admin** (recommended, works automatically) or
disable privacy mode in **@BotFather → /setprivacy → Disable**.

---

## 🚀 Self-host your own public bot

```bash
cp .env.example .env      # then set BOT_TOKEN (from @BotFather)
pip install -r requirements.txt
python bot.py
```

No `OWNER_ID` is needed — permissions come from each group's own Telegram
admins. Optional env vars are documented in `.env.example`.

### Run permanently (auto-start + auto-restart)

A ready-made `systemd` service is included:

```bash
sudo bash systemd/install.sh
```

Everyday commands:

```bash
sudo systemctl status    telegram-guard   # is it running?
sudo journalctl -u telegram-guard -f      # live logs
sudo systemctl restart   telegram-guard   # after editing code/.env
sudo systemctl stop      telegram-guard
```

### Optional env vars

| Var | Default | Meaning |
|---|---|---|
| `DB_PATH` | `guard.db` | SQLite file path |
| `LOG_CHANNEL` | – | Optional channel/group ID for bot-wide mod-log events |
| `FILTERS_LIMIT` / `NOTES_LIMIT` / `BLOCKLIST_LIMIT` | 200 / 1000 / 200 | Per-chat limits |
| `CAS_API` | `https://api.cas.chat` | Combot Anti-Spam API base |

`LOG_CHANNEL` is optional and for the bot operator only; normal group admins do
not need it.

---

## ✨ Features

### 🚪 Join guard (Rose + Shieldy)
* `/captcha [mode]` — 10 verification modes: `math_basic`, `math_multiply`,
  `math_mixed`, `text_code`, `logic`, `pattern`, `scramble`, `sequence`,
  `emoji`, plus legacy aliases `math`, `text`, `button`; `off` disables.
* `/captchatimeout 180` — solve window; fail → auto-kick (`/captchakick on|off`)
* `/captchastrict on|off` — unverified members can't talk (messages deleted)
* `/underattack [10m]` / `/underattack off` — raid shield
* `/setminage 24` — reject brand-new accounts (ID-heuristic estimate)
* `/cas on|off` — Combot Anti-Spam global list check on join / join requests

### 🌊 Flood & raid
* `/antiflood on|off`, `/setflood 5`, `/setfloodtime 5`,
  `/setfloodaction mute|kick|ban`
* `/antiraid on|off`, `/setraidmax 3`, `/setraidwindow 60`,
  `/setraidduration 10m`

### ⚖ Moderation
* `/warn`, `/dwarn`, `/warns`, `/resetwarns`, `/warnlimit 3`,
  `/warnaction ban|kick|mute|none`
* `/ban`, `/tban 1d`, `/unban`, `/mute`, `/tmute 2h`, `/unmute`, `/kick`
* `/pin`, `/unpin`, `/report` or `@admins`, `/reports on|off`
* `/approve`, `/disapprove`, `/approvals`

### 🔒 Locks
`/lock <type>`, `/unlock <type>`, `/locks` — types:
`urls, invitelinks, forwards, stickers, gifs, videos, videonotes, photos,
documents, audio, voice, media, commands, anonchannel, all`

### 🚫 Blocklists / 🔎 Filters / 📝 Notes
* `/addblocklist word`, `/rmblocklist word`, `/blocklists`,
  `/blocklistmode delete|warn|mute|kick|ban`
* `/filter keyword text`, `/stop keyword`, `/filters`
* `/save name text`, `/get name` or `#name`, `/notes`, `/clear name`
* Placeholders: `{first} {last} {fullname} {username} {id} {chatname} {count}`
* Buttons in texts: `[Text](buttonurl://https://example.com)`

### ⛓ Federations
`/newfed name`, `/joinfed <id>`, `/leavefed`, `/fban @user reason`,
`/unfban`, `/fbans`, `/fedinfo`, `/fpromote`, `/fdemote`, `/delfed confirm`

### 👋 Welcome & cleanup
* `/setwelcome`, `/welcome on|off`, `/resetwelcome`
* `/setgoodbye`, `/goodbye on|off`, `/resetgoodbye`
* `/rules`, `/setrules`, `/clearrules`
* `/cleanservice on|off`, `/cleanwelcome on|off`, `/delcmds on|off`

### 📊 Stats
`/stats`, `/top`, `/me` — per-chat message/event totals and weekly leaderboard

### ℹ️ Misc
`/start` (with Add-to-group button), `/help` (localized), `/helpall`,
`/settings`, `/info [@user]`, `/id`, `/ping`, `/lang`.

---

## 🌐 Languages (21)

简体中文 • 繁體中文 • English • Español • हिन्दी • العربية • বাংলা •
Português • Русский • 日本語 • Deutsch • Français • Bahasa Indonesia • 한국어 •
Tiếng Việt • Türkçe • Italiano • فارسی • ไทย • Polski • Українська

---

## 🔐 Privacy & data

See [PRIVACY.md](PRIVACY.md). Short version: the bot stores group settings,
warns, filters, notes, blocklists, approvals, federations and usage counters
locally in SQLite (`guard.db`) and only calls Telegram's Bot API and (for CAS
checks) `api.cas.chat`. Nothing is sold or shared with third parties.

---

## 🛠 Project layout

```
bot.py            entry point (env, handlers, command menu, polling)
config.py         env configuration (no owner/sudo list in public edition)
guard/
  permissions.py  public-bot admin guards (per-chat reach only)
  pipeline.py     single message pipeline (order-critical checks)
  captcha.py      join guard, CAPTCHA, under-attack, min-age, join requests, /cas
  cas.py          Combot Anti-Spam client (cached)
  moderation.py   warns/mutes/bans/reports/approvals
  locks.py        content locks
  words.py        blocklists/filters/notes
  antiflood.py    flood + raid detection
  federation.py   shared-ban federations
  welcome.py      welcome/goodbye/rules/cleanup + bot-added onboarding
  analytics.py    usage stats + flush job
  settings.py     help/settings/info commands + bot-added handler
  state.py        cached per-chat settings
  db.py           SQLite layer
```

## License

MIT — see [LICENSE](LICENSE).
