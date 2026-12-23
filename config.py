import os


def _load_env(path: str = ".env") -> None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())
    except FileNotFoundError:
        pass


_load_env()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
DB_PATH = os.environ.get("DB_PATH", "guard.db")
LOG_CHANNEL = int(os.environ.get("LOG_CHANNEL", "0") or 0)
FILTERS_LIMIT = int(os.environ.get("FILTERS_LIMIT", "200"))
NOTES_LIMIT = int(os.environ.get("NOTES_LIMIT", "1000"))
BLOCKLIST_LIMIT = int(os.environ.get("BLOCKLIST_LIMIT", "200"))
CAS_API = os.environ.get("CAS_API", "https://api.cas.chat")
