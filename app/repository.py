from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

from app.database import Database, dumps_json
from app.schemas import DailyBrief, NotificationSettings, RuleSettings, TodayEvent

DEFAULT_USER_ID = 1
DEFAULT_USER_EMAIL = "owner@morning-mission.local"


class Repository:
    """Persistence layer for the Morning Mission MVP."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def bootstrap(self, timezone_name: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO users (id, email, timezone, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (DEFAULT_USER_ID, DEFAULT_USER_EMAIL, timezone_name, now),
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO notification_settings (
                    user_id,
                    morning_notification_time,
                    summary_limit,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (DEFAULT_USER_ID, "07:00", 3, now, now),
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO importance_rules (
                    user_id,
                    keywords_json,
                    attendee_threshold,
                    score_threshold,
                    early_hour,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (DEFAULT_USER_ID, dumps_json(["발표", "면접", "병원", "회의"]), 3, 4, 10, now, now),
            )
            connection.commit()

    def get_user_timezone(self, user_id: int = DEFAULT_USER_ID) -> str:
        with self.database.connect() as connection:
            row = connection.execute("SELECT timezone FROM users WHERE id = ?", (user_id,)).fetchone()
        return row["timezone"] if row else "Asia/Seoul"

    def get_notification_settings(self, user_id: int = DEFAULT_USER_ID) -> NotificationSettings:
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT morning_notification_time, summary_limit
                FROM notification_settings
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return NotificationSettings()
        return NotificationSettings.model_validate(dict(row))

    def update_notification_settings(
        self,
        settings: NotificationSettings,
        user_id: int = DEFAULT_USER_ID,
    ) -> NotificationSettings:
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                UPDATE notification_settings
                SET morning_notification_time = ?, summary_limit = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (
                    settings.morning_notification_time,
                    settings.summary_limit,
                    now,
                    user_id,
                ),
            )
            connection.commit()
        return settings

    def get_rule_settings(self, user_id: int = DEFAULT_USER_ID) -> RuleSettings:
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT keywords_json, attendee_threshold, score_threshold, early_hour
                FROM importance_rules
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return RuleSettings()
        payload = dict(row)
        payload["keywords"] = json.loads(payload.pop("keywords_json"))
        return RuleSettings.model_validate(payload)

    def update_rule_settings(self, settings: RuleSettings, user_id: int = DEFAULT_USER_ID) -> RuleSettings:
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                UPDATE importance_rules
                SET keywords_json = ?, attendee_threshold = ?, score_threshold = ?, early_hour = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (
                    dumps_json(settings.keywords),
                    settings.attendee_threshold,
                    settings.score_threshold,
                    settings.early_hour,
                    now,
                    user_id,
                ),
            )
            connection.commit()
        return settings

    def get_google_connection(self, user_id: int = DEFAULT_USER_ID) -> dict[str, Any] | None:
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT user_id, calendar_id, access_token, refresh_token, token_expiry, scope, connected_at
                FROM google_connections
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        return dict(row) if row else None

    def save_google_connection(
        self,
        access_token: str,
        refresh_token: str | None,
        token_expiry: str | None,
        scope: str,
        calendar_id: str = "primary",
        user_id: int = DEFAULT_USER_ID,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO google_connections (
                    user_id,
                    calendar_id,
                    access_token,
                    refresh_token,
                    token_expiry,
                    scope,
                    connected_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    calendar_id = excluded.calendar_id,
                    access_token = excluded.access_token,
                    refresh_token = COALESCE(excluded.refresh_token, google_connections.refresh_token),
                    token_expiry = excluded.token_expiry,
                    scope = excluded.scope,
                    connected_at = excluded.connected_at
                """,
                (user_id, calendar_id, access_token, refresh_token, token_expiry, scope, now),
            )
            connection.commit()

    def replace_events(self, events: list[TodayEvent], user_id: int = DEFAULT_USER_ID) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as connection:
            connection.execute(
                "DELETE FROM calendar_events WHERE user_id = ? AND provider = 'google'",
                (user_id,),
            )
            connection.executemany(
                """
                INSERT INTO calendar_events (
                    user_id,
                    provider,
                    external_id,
                    title,
                    start_at,
                    end_at,
                    location,
                    attendees_count,
                    is_all_day,
                    score,
                    reason_json,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        user_id,
                        event.provider,
                        event.external_id,
                        event.title,
                        event.start_at.isoformat(),
                        event.end_at.isoformat(),
                        event.location,
                        event.attendees_count,
                        1 if event.is_all_day else 0,
                        event.score,
                        dumps_json(event.reasons),
                        now,
                    )
                    for event in events
                ],
            )
            connection.commit()

    def get_events_for_day(self, target_day: date, user_id: int = DEFAULT_USER_ID) -> list[TodayEvent]:
        day_prefix = target_day.isoformat()
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT external_id, provider, title, start_at, end_at, location,
                       attendees_count, is_all_day, score, reason_json
                FROM calendar_events
                WHERE user_id = ? AND substr(start_at, 1, 10) = ?
                ORDER BY start_at ASC
                """,
                (user_id, day_prefix),
            ).fetchall()
        events: list[TodayEvent] = []
        for row in rows:
            payload = dict(row)
            payload["is_all_day"] = bool(payload["is_all_day"])
            payload["reasons"] = json.loads(payload.pop("reason_json"))
            events.append(TodayEvent.model_validate(payload))
        return events

    def save_daily_brief(self, brief: DailyBrief, user_id: int = DEFAULT_USER_ID) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO daily_briefs (
                    user_id,
                    brief_date,
                    summary_text,
                    mission_level,
                    important_event_count,
                    total_event_count,
                    important_events_json,
                    generated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, brief_date) DO UPDATE SET
                    summary_text = excluded.summary_text,
                    mission_level = excluded.mission_level,
                    important_event_count = excluded.important_event_count,
                    total_event_count = excluded.total_event_count,
                    important_events_json = excluded.important_events_json,
                    generated_at = excluded.generated_at
                """,
                (
                    user_id,
                    brief.brief_date.isoformat(),
                    brief.summary_text,
                    brief.mission_level,
                    brief.important_event_count,
                    brief.total_event_count,
                    dumps_json([item.model_dump(mode="json") for item in brief.important_events]),
                    now,
                ),
            )
            connection.commit()

    def get_daily_brief(self, target_day: date, user_id: int = DEFAULT_USER_ID) -> DailyBrief | None:
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT brief_date, summary_text, mission_level, important_event_count,
                       total_event_count, important_events_json
                FROM daily_briefs
                WHERE user_id = ? AND brief_date = ?
                """,
                (user_id, target_day.isoformat()),
            ).fetchone()
        if row is None:
            return None
        payload = dict(row)
        payload["important_events"] = json.loads(payload.pop("important_events_json"))
        return DailyBrief.model_validate(payload)

    def upsert_device_token(self, token: str, platform: str, user_id: int = DEFAULT_USER_ID) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO device_tokens (user_id, platform, token, is_active, updated_at)
                VALUES (?, ?, ?, 1, ?)
                ON CONFLICT(token) DO UPDATE SET
                    user_id = excluded.user_id,
                    platform = excluded.platform,
                    is_active = 1,
                    updated_at = excluded.updated_at
                """,
                (user_id, platform, token, now),
            )
            connection.commit()
            row = connection.execute(
                """
                SELECT COUNT(*) AS token_count
                FROM device_tokens
                WHERE user_id = ? AND is_active = 1
                """,
                (user_id,),
            ).fetchone()
        return int(row["token_count"]) if row else 0

    def get_active_device_tokens(self, user_id: int = DEFAULT_USER_ID) -> list[str]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT token
                FROM device_tokens
                WHERE user_id = ? AND is_active = 1
                """,
                (user_id,),
            ).fetchall()
        return [row["token"] for row in rows]
