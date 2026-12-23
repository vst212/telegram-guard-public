import aiosqlite
from telegram.ext import ContextTypes

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    chat_id INTEGER NOT NULL,
    key TEXT NOT NULL,
    value TEXT,
    PRIMARY KEY (chat_id, key)
);
CREATE TABLE IF NOT EXISTS warns (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    reasons TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (chat_id, user_id)
);
CREATE TABLE IF NOT EXISTS filters (
    chat_id INTEGER NOT NULL,
    keyword TEXT NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (chat_id, keyword)
);
CREATE TABLE IF NOT EXISTS notes (
    chat_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (chat_id, name)
);
CREATE TABLE IF NOT EXISTS blocklist (
    chat_id INTEGER NOT NULL,
    trigger TEXT NOT NULL,
    PRIMARY KEY (chat_id, trigger)
);
CREATE TABLE IF NOT EXISTS approvals (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);
CREATE TABLE IF NOT EXISTS feds (
    fed_id TEXT PRIMARY KEY,
    owner_id INTEGER NOT NULL,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fed_admins (
    fed_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    PRIMARY KEY (fed_id, user_id)
);
CREATE TABLE IF NOT EXISTS fed_bans (
    fed_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (fed_id, user_id)
);
CREATE TABLE IF NOT EXISTS stats_messages (
    day TEXT NOT NULL,
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, chat_id, user_id)
);
CREATE TABLE IF NOT EXISTS stats_events (
    day TEXT NOT NULL,
    chat_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, chat_id, kind)
);
CREATE TABLE IF NOT EXISTS users_cache (
    user_id INTEGER PRIMARY KEY,
    first_name TEXT,
    username TEXT
);
"""


class Database:
    def __init__(self, path: str = DB_PATH):
        self.path = path
        self.conn: aiosqlite.Connection | None = None

    async def connect(self):
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.execute("PRAGMA busy_timeout=5000")
        await self.conn.executescript(SCHEMA)
        await self.conn.commit()
        return self

    async def close(self):
        if self.conn:
            await self.conn.close()

    async def execute(self, sql: str, params=()):
        assert self.conn is not None
        cur = await self.conn.execute(sql, params)
        await self.conn.commit()
        return cur

    async def fetchone(self, sql: str, params=()):
        assert self.conn is not None
        cur = await self.conn.execute(sql, params)
        row = await cur.fetchone()
        await cur.close()
        return row

    async def fetchall(self, sql: str, params=()):
        assert self.conn is not None
        cur = await self.conn.execute(sql, params)
        rows = await cur.fetchall()
        await cur.close()
        return rows

    async def get_setting(self, chat_id: int, key: str, default=None):
        row = await self.fetchone("SELECT value FROM settings WHERE chat_id=? AND key=?", (chat_id, key))
        if row is None:
            return default
        import json
        try:
            return json.loads(row["value"])
        except (ValueError, TypeError):
            return default

    async def set_setting(self, chat_id: int, key: str, value) -> None:
        import json
        await self.execute(
            "INSERT INTO settings(chat_id,key,value) VALUES(?,?,?) "
            "ON CONFLICT(chat_id,key) DO UPDATE SET value=excluded.value",
            (chat_id, key, json.dumps(value)),
        )

    async def del_setting(self, chat_id: int, key: str) -> None:
        await self.execute("DELETE FROM settings WHERE chat_id=? AND key=?", (chat_id, key))

    async def all_settings(self, chat_id: int) -> dict:
        rows = await self.fetchall("SELECT key,value FROM settings WHERE chat_id=?", (chat_id,))
        import json
        out = {}
        for r in rows:
            try:
                out[r["key"]] = json.loads(r["value"])
            except (ValueError, TypeError):
                pass
        return out


def get_db(context: ContextTypes.DEFAULT_TYPE) -> Database:
    return context.bot_data["db"]
