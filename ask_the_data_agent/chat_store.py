"""Local SQLite storage for workspace conversations."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sqlite3
import uuid


DEFAULT_PATH = Path(__file__).resolve().parent / "data" / "chat_history.sqlite3"


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class ChatStore:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get("ZIPTTO_CHAT_DB", DEFAULT_PATH))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL REFERENCES sessions(id),
                    role TEXT NOT NULL, content TEXT NOT NULL,
                    payload TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS messages_session_order
                    ON messages(session_id, id);
            """)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def create_session(self):
        session_id, now = uuid.uuid4().hex, timestamp()
        with self.connection() as db:
            db.execute("INSERT INTO sessions VALUES (?, ?, ?, ?)",
                       (session_id, "New conversation", now, now))
        return session_id

    def get_session(self, session_id):
        with self.connection() as db:
            row = db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return dict(row) if row else None

    def list_sessions(self):
        with self.connection() as db:
            rows = db.execute("SELECT * FROM sessions ORDER BY updated_at DESC, id").fetchall()
        return [dict(row) for row in rows]

    def rename(self, session_id, title):
        title = title.strip()[:80]
        if not title:
            raise ValueError("Enter a conversation name.")
        with self.connection() as db:
            db.execute("UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
                       (title, timestamp(), session_id))

    def messages(self, session_id):
        with self.connection() as db:
            rows = db.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY id", (session_id,)
            ).fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]

    def add_message(self, session_id, role, content, payload=None):
        if role not in {"user", "assistant"}:
            raise ValueError("Unsupported message role.")
        now = timestamp()
        with self.connection() as db:
            db.execute("INSERT INTO messages(session_id, role, content, payload, created_at) "
                       "VALUES (?, ?, ?, ?, ?)",
                       (session_id, role, content, json.dumps(payload or {}), now))
            if role == "user":
                db.execute("UPDATE sessions SET title = ? WHERE id = ? AND title = ?",
                           (content.strip()[:64] or "New conversation", session_id, "New conversation"))
            db.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
