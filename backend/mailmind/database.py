import sqlite3
import os
import sys
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")

def default_database_path() -> Path:
    """Return the current user's private MailMind database location."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "MailMind" / "mailmind.sqlite3"

def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout = 5000")
    db.executescript(SCHEMA.read_text(encoding="utf-8"))
    fts_sql = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='messages_fts'").fetchone()
    if fts_sql and "content=''" in (fts_sql[0] or "").replace(" ", ""):
        # Earlier Phase 2 builds used a contentless FTS table that could not
        # return its message_id. Recreate it from the authoritative message rows.
        db.execute("DROP TABLE messages_fts")
        db.execute("CREATE VIRTUAL TABLE messages_fts USING fts5(message_id UNINDEXED, subject, sender, body_text)")
        db.execute(
            "INSERT INTO messages_fts(message_id,subject,sender,body_text) "
            "SELECT id,COALESCE(subject,''),COALESCE(sender_name,''),COALESCE(body_text,'') FROM messages"
        )
        db.commit()
    return db
