# Privacy Notice

Telegram Guard is a self-hosted, free, public multi-tenant Telegram bot.

## What is stored

Data is stored locally in a SQLite database (`guard.db`) on the operator's
server, scoped to each Telegram chat:

- per-chat settings (captcha mode, flood/raid settings, language, welcome/rules text)
- warnings and approved-user lists
- blocklists, filters and notes
- federation membership, federation bans and federation admins
- message counters and event counters (joins, leaves, warns, bans, kicks, mutes)
- cached user names/usernames for leaderboards

## What is not stored

- It does not read or store message content beyond processing it in memory for
  filters, blocklists, CAPTCHA verification and notes.
- CAPTCHA pending state is kept in memory only and is lost on restart.
- No payments, no analytics SDKs, no advertising, no data selling.

## Third parties

The bot calls Telegram's Bot API to function. For CAS checks it sends a Telegram
user ID to `https://api.cas.chat` (configurable). No message content is sent to
CAS.

## Removing data

Group admins can reset settings/notes/filters via bot commands. To remove all
stored data for a group or the whole bot, the operator can stop the bot and
delete `guard.db` (and its `-wal`/`-shm` files).
