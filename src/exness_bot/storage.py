"""Versioned transactional local state. Secrets must never be passed here."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .migrations import migrate


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA busy_timeout=5000")
        try:
            migrate(self.db)
        except Exception:
            self.db.close()
            raise
        # Restart never restores an entry permission.
        self.set("paused", True)
        self.set("reconciliation_session_valid", False)
        self.event("startup", {"entries": "blocked"})

    def event(self, kind, payload):
        with self.db:
            self.db.execute("INSERT INTO events(timestamp,kind,payload) VALUES (?,?,?)",
                            (datetime.now(timezone.utc).isoformat(), kind, json.dumps(payload, allow_nan=False)))

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (key, json.dumps(value, allow_nan=False)))

    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def reserve_intent(self, key, payload):
        """Unique reservation survives restart; ambiguous intents are never resubmitted."""
        try:
            with self.db:
                self.db.execute("INSERT INTO intents VALUES (?, 'reserved', ?)", (key, json.dumps(payload, allow_nan=False)))
            return True
        except sqlite3.IntegrityError:
            return False

    def notify(self, kind, message):
        with self.db:
            self.db.execute("INSERT INTO notification_outbox(created_at,kind,message) VALUES (?,?,?)",
                (datetime.now(timezone.utc).isoformat(), kind, message))

    def deliver_notifications(self, api, owner_id, limit=5):
        # At-least-once delivery: a crash after send may duplicate a notice, never a trade.
        rows = self.db.execute("SELECT id,message FROM notification_outbox WHERE delivered_at IS NULL ORDER BY id LIMIT ?", (limit,)).fetchall()
        for identifier, message in rows:
            with self.db:
                self.db.execute("UPDATE notification_outbox SET attempts=attempts+1 WHERE id=?", (identifier,))
            api.call("sendMessage", chat_id=owner_id, text=message)
            with self.db:
                self.db.execute("UPDATE notification_outbox SET delivered_at=? WHERE id=?",
                    (datetime.now(timezone.utc).isoformat(), identifier))

    def backup(self, destination):
        # sqlite connection context managers commit/rollback; they do not close.
        # Explicit close is required to release the backup file on Windows.
        target = sqlite3.connect(destination)
        try:
            self.db.backup(target)
        finally:
            target.close()

    def close(self):
        self.db.close()
