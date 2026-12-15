"""Versioned transactional local state. Secrets must never be passed here."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            raise RuntimeError("Unsupported database schema")
        with self.db:
            self.db.executescript('''
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL,
                    kind TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS events_kind_time ON events(kind, timestamp);
                CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS intents (
                    id TEXT PRIMARY KEY, status TEXT NOT NULL, payload TEXT NOT NULL);
                PRAGMA user_version=1;
            ''')
        # Restart never restores an entry permission.
        self.set("paused", True)
        self.event("startup", {"entries": "blocked"})

    def event(self, kind, payload):
        with self.db:
            self.db.execute("INSERT INTO events(timestamp,kind,payload) VALUES (?,?,?)",
                            (datetime.now(timezone.utc).isoformat(), kind, json.dumps(payload)))

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (key, json.dumps(value)))

    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def reserve_intent(self, key, payload):
        """Unique reservation survives restart; ambiguous intents are never resubmitted."""
        try:
            with self.db:
                self.db.execute("INSERT INTO intents VALUES (?, 'reserved', ?)", (key, json.dumps(payload)))
            return True
        except sqlite3.IntegrityError:
            return False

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
