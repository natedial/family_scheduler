"""SQLite storage for processed family scheduler items."""

import hashlib
import json
import logging
import sqlite3
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


def _hash_body(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


class Database:
    def __init__(self, db_path: str = "data/scheduler.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS processed_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT UNIQUE NOT NULL,
                    sender TEXT,
                    subject TEXT,
                    input_date TEXT,
                    processed_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    category TEXT,
                    urgency TEXT,
                    confidence INTEGER,
                    analysis_result TEXT,
                    scheduling TEXT,
                    calendar_event_id TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_message_id ON processed_items(message_id);
                CREATE INDEX IF NOT EXISTS idx_processed_date ON processed_items(processed_date);
                CREATE INDEX IF NOT EXISTS idx_category ON processed_items(category);
            """)
            logger.info(f"Database initialized at {self.db_path}")

    def is_processed(self, body: str) -> bool:
        message_id = _hash_body(body)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT 1 FROM processed_items WHERE message_id = ?",
                (message_id,),
            )
            return cursor.fetchone() is not None

    def save(
        self,
        body: str,
        sender: str,
        subject: str,
        input_date: str,
        category: str,
        analysis_result: dict,
    ) -> str:
        """
        Persist a processed item. Returns the message_id (sha256 hash of body).
        Raises sqlite3.IntegrityError if already stored (caller should check is_processed first).
        """
        message_id = _hash_body(body)
        scheduling = analysis_result.get("scheduling")

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO processed_items
                (message_id, sender, subject, input_date, category,
                 urgency, confidence, analysis_result, scheduling)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    sender,
                    subject,
                    input_date,
                    category,
                    analysis_result.get("urgency"),
                    analysis_result.get("confidence"),
                    json.dumps(analysis_result),
                    json.dumps(scheduling) if scheduling else None,
                ),
            )
        logger.info(f"Saved item: {subject} ({message_id[:8]}...)")
        return message_id

    def get_by_id(self, message_id: str) -> Optional[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM processed_items WHERE message_id = ?",
                (message_id,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_recent(self, days: int = 7) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM processed_items
                WHERE processed_date >= datetime('now', ?)
                ORDER BY processed_date DESC
                """,
                (f"-{days} days",),
            )
            return [dict(row) for row in cursor.fetchall()]

    def set_calendar_event_id(self, message_id: str, calendar_event_id: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE processed_items SET calendar_event_id = ? WHERE message_id = ?",
                (calendar_event_id, message_id),
            )
