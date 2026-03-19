from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator


SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        email TEXT NOT NULL,
        timezone TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS google_connections (
        user_id INTEGER PRIMARY KEY,
        calendar_id TEXT NOT NULL DEFAULT 'primary',
        access_token TEXT NOT NULL,
        refresh_token TEXT,
        token_expiry TEXT,
        scope TEXT NOT NULL,
        connected_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notification_settings (
        user_id INTEGER PRIMARY KEY,
        morning_notification_time TEXT NOT NULL,
        summary_limit INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS importance_rules (
        user_id INTEGER PRIMARY KEY,
        keywords_json TEXT NOT NULL,
        attendee_threshold INTEGER NOT NULL,
        score_threshold INTEGER NOT NULL,
        early_hour INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS device_tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        platform TEXT NOT NULL,
        token TEXT NOT NULL UNIQUE,
        is_active INTEGER NOT NULL DEFAULT 1,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS calendar_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        provider TEXT NOT NULL,
        external_id TEXT NOT NULL,
        title TEXT NOT NULL,
        start_at TEXT NOT NULL,
        end_at TEXT NOT NULL,
        location TEXT NOT NULL DEFAULT '',
        attendees_count INTEGER NOT NULL DEFAULT 0,
        is_all_day INTEGER NOT NULL DEFAULT 0,
        score INTEGER NOT NULL DEFAULT 0,
        reason_json TEXT NOT NULL DEFAULT '[]',
        updated_at TEXT NOT NULL,
        UNIQUE (user_id, provider, external_id),
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS daily_briefs (
        user_id INTEGER NOT NULL,
        brief_date TEXT NOT NULL,
        summary_text TEXT NOT NULL,
        mission_level TEXT NOT NULL,
        important_event_count INTEGER NOT NULL,
        total_event_count INTEGER NOT NULL,
        important_events_json TEXT NOT NULL,
        generated_at TEXT NOT NULL,
        PRIMARY KEY (user_id, brief_date),
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """,
)


@dataclass(slots=True)
class Database:
    """Thin sqlite database wrapper for the MVP."""

    database_path: Path

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            for statement in SCHEMA_STATEMENTS:
                connection.execute(statement)
            connection.commit()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
        finally:
            connection.close()


def dumps_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True)
