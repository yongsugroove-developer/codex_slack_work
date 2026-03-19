from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from requests import RequestException

from app.repository import DEFAULT_USER_ID, Repository
from app.schemas import RefreshResult
from app.services.briefing import build_daily_brief
from app.services.google_calendar import GoogleCalendarService
from app.services.importance import score_event
from app.services.notifications import NotificationService


class MissionServiceError(RuntimeError):
    """Raised when the daily mission refresh flow fails."""


@dataclass(slots=True)
class MorningMissionService:
    repository: Repository
    google_service: GoogleCalendarService
    notification_service: NotificationService

    def refresh_today_brief(self, user_id: int = DEFAULT_USER_ID) -> RefreshResult:
        connection = self.repository.get_google_connection(user_id)
        if connection is None:
            raise MissionServiceError("Google Calendar를 먼저 연결해주세요.")

        try:
            fresh_connection = self.google_service.ensure_fresh_connection(connection)
            if fresh_connection["access_token"] != connection["access_token"]:
                self.repository.save_google_connection(
                    access_token=fresh_connection["access_token"],
                    refresh_token=fresh_connection.get("refresh_token"),
                    token_expiry=fresh_connection.get("token_expiry"),
                    scope=fresh_connection.get("scope", connection["scope"]),
                    calendar_id=fresh_connection.get("calendar_id", connection["calendar_id"]),
                    user_id=user_id,
                )

            timezone_name = self.repository.get_user_timezone(user_id)
            rules = self.repository.get_rule_settings(user_id)
            notification = self.repository.get_notification_settings(user_id)
            raw_events = self.google_service.fetch_today_events(fresh_connection, timezone_name)
            scored_events = [score_event(event, rules) for event in raw_events]

            self.repository.replace_events(scored_events, user_id)
            target_day = datetime.now(ZoneInfo(timezone_name)).date()
            brief = build_daily_brief(target_day, scored_events, rules, notification)
            self.repository.save_daily_brief(brief, user_id)

            device_tokens = self.repository.get_active_device_tokens(user_id)
            push_result = self.notification_service.send_daily_brief(device_tokens, brief)
            return RefreshResult(
                fetched_count=len(scored_events),
                important_count=brief.important_event_count,
                pushed_device_count=push_result.sent_count,
                message=push_result.message,
            )
        except RequestException as error:
            raise MissionServiceError(f"Google 동기화에 실패했습니다: {error}") from error

    def run_if_due(self, now: datetime | None = None, user_id: int = DEFAULT_USER_ID) -> RefreshResult:
        timezone_name = self.repository.get_user_timezone(user_id)
        current_time = (now or datetime.now(ZoneInfo(timezone_name))).astimezone(ZoneInfo(timezone_name))
        notification = self.repository.get_notification_settings(user_id)
        due_time = current_time.strftime("%H:%M")

        if due_time != notification.morning_notification_time:
            return RefreshResult(
                fetched_count=0,
                important_count=0,
                pushed_device_count=0,
                message="아직 알림 시각이 아니므로 브리핑 생성을 건너뛰었습니다.",
            )

        return self.refresh_today_brief(user_id)
