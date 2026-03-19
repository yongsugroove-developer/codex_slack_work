from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import requests

from app.config import Settings
from app.schemas import TodayEvent

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"
GOOGLE_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"


class GoogleCalendarService:
    """Google OAuth and event sync helpers for the MVP."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = requests.Session()

    def is_configured(self) -> bool:
        return bool(self.settings.google_client_id and self.settings.google_client_secret)

    def build_login_url(self, state: str) -> str:
        if not self.is_configured():
            raise ValueError("Google OAuth settings are not configured.")
        query = urlencode(
            {
                "client_id": self.settings.google_client_id,
                "redirect_uri": self.settings.google_redirect_uri,
                "response_type": "code",
                "access_type": "offline",
                "include_granted_scopes": "true",
                "prompt": "consent",
                "scope": GOOGLE_SCOPE,
                "state": state,
            }
        )
        return f"{GOOGLE_AUTH_URL}?{query}"

    def exchange_code(self, code: str) -> dict[str, Any]:
        response = self.session.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": self.settings.google_client_id,
                "client_secret": self.settings.google_client_secret,
                "redirect_uri": self.settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(payload.get("expires_in", 3600)))
        return {
            "access_token": payload["access_token"],
            "refresh_token": payload.get("refresh_token"),
            "token_expiry": expires_at.isoformat(),
            "scope": payload.get("scope", GOOGLE_SCOPE),
        }

    def refresh_access_token(self, refresh_token: str) -> dict[str, str]:
        response = self.session.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": self.settings.google_client_id,
                "client_secret": self.settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(payload.get("expires_in", 3600)))
        return {
            "access_token": payload["access_token"],
            "token_expiry": expires_at.isoformat(),
        }

    def ensure_fresh_connection(self, connection: dict[str, Any]) -> dict[str, Any]:
        token_expiry_raw = connection.get("token_expiry")
        refresh_token = connection.get("refresh_token")
        if not token_expiry_raw or not refresh_token:
            return connection

        token_expiry = datetime.fromisoformat(token_expiry_raw)
        if token_expiry > datetime.now(timezone.utc) + timedelta(minutes=5):
            return connection

        refreshed = self.refresh_access_token(refresh_token)
        updated = dict(connection)
        updated.update(refreshed)
        return updated

    def fetch_today_events(self, connection: dict[str, Any], timezone_name: str) -> list[TodayEvent]:
        calendar_id = connection.get("calendar_id", "primary")
        now_tz = datetime.now(ZoneInfo(timezone_name))
        day_start = datetime.combine(now_tz.date(), time.min, tzinfo=ZoneInfo(timezone_name))
        day_end = datetime.combine(now_tz.date(), time.max, tzinfo=ZoneInfo(timezone_name))

        response = self.session.get(
            GOOGLE_EVENTS_URL.format(calendar_id=calendar_id),
            headers={"Authorization": f"Bearer {connection['access_token']}"},
            params={
                "timeMin": day_start.isoformat(),
                "timeMax": day_end.isoformat(),
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": 50,
            },
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        return [self._map_event(item, timezone_name) for item in payload.get("items", []) if item.get("status") != "cancelled"]

    def _map_event(self, payload: dict[str, Any], timezone_name: str) -> TodayEvent:
        start_payload = payload.get("start", {})
        end_payload = payload.get("end", {})
        is_all_day = "date" in start_payload
        start_at = self._parse_google_time(start_payload, timezone_name, is_all_day)
        end_at = self._parse_google_time(end_payload, timezone_name, is_all_day)
        attendees_count = len(payload.get("attendees", []))
        return TodayEvent(
            external_id=payload["id"],
            provider="google",
            title=payload.get("summary", "제목 없는 일정"),
            start_at=start_at,
            end_at=end_at,
            location=payload.get("location", ""),
            attendees_count=attendees_count,
            is_all_day=is_all_day,
            score=0,
            reasons=[],
        )

    def _parse_google_time(
        self,
        payload: dict[str, Any],
        timezone_name: str,
        is_all_day: bool,
    ) -> datetime:
        tzinfo = ZoneInfo(timezone_name)
        if is_all_day:
            target_date = date.fromisoformat(payload["date"])
            return datetime.combine(target_date, time.min, tzinfo=tzinfo)
        raw_value = payload["dateTime"]
        return datetime.fromisoformat(raw_value).astimezone(tzinfo)
