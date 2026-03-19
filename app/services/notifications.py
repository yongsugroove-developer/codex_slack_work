from __future__ import annotations

import logging
from dataclasses import dataclass

import firebase_admin
from firebase_admin import credentials, messaging

from app.config import Settings
from app.schemas import DailyBrief

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PushResult:
    sent_count: int
    message: str


class NotificationService:
    """FCM sender that degrades gracefully when credentials are absent."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._initialized = False

    def initialize(self) -> None:
        credentials_path = self.settings.firebase_credentials_path
        if credentials_path is None or not credentials_path.exists():
            logger.info("FCM skipped because service account credentials are not configured.")
            return

        if firebase_admin._apps:
            self._initialized = True
            return

        firebase_admin.initialize_app(credentials.Certificate(str(credentials_path)))
        self._initialized = True

    def send_daily_brief(self, tokens: list[str], brief: DailyBrief) -> PushResult:
        if not tokens:
            return PushResult(sent_count=0, message="등록된 안드로이드 디바이스가 없습니다.")

        if not self._initialized:
            return PushResult(sent_count=0, message="FCM 자격 증명이 없어 푸시를 건너뛰었습니다.")

        message = messaging.MulticastMessage(
            tokens=tokens,
            notification=messaging.Notification(
                title="Morning Mission",
                body=brief.summary_text,
            ),
            data={
                "briefDate": brief.brief_date.isoformat(),
                "missionLevel": brief.mission_level,
                "importantEventCount": str(brief.important_event_count),
            },
        )
        response = messaging.send_each_for_multicast(message)
        return PushResult(
            sent_count=response.success_count,
            message=f"총 {len(tokens)}개 디바이스 중 {response.success_count}개에 푸시를 전송했습니다.",
        )
