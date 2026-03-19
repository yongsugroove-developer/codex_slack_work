from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class RuleSettings(BaseModel):
    keywords: list[str] = Field(default_factory=lambda: ["발표", "면접", "병원", "회의"])
    attendee_threshold: int = Field(default=3, ge=1, le=50)
    score_threshold: int = Field(default=4, ge=1, le=20)
    early_hour: int = Field(default=10, ge=0, le=23)

    @field_validator("keywords")
    @classmethod
    def normalize_keywords(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item.strip()]
        return cleaned[:20]


class NotificationSettings(BaseModel):
    morning_notification_time: str = Field(default="07:00", pattern=r"^\d{2}:\d{2}$")
    summary_limit: int = Field(default=3, ge=1, le=10)


class DeviceTokenCreate(BaseModel):
    token: str = Field(min_length=20, max_length=512)
    platform: str = Field(default="android", pattern=r"^(android)$")


class TodayEvent(BaseModel):
    external_id: str
    provider: str
    title: str
    start_at: datetime
    end_at: datetime
    location: str = ""
    attendees_count: int = 0
    is_all_day: bool = False
    score: int = 0
    reasons: list[str] = Field(default_factory=list)


class DailyBrief(BaseModel):
    brief_date: date
    summary_text: str
    mission_level: str
    important_event_count: int
    total_event_count: int
    important_events: list[TodayEvent] = Field(default_factory=list)


class GoogleConnectionStatus(BaseModel):
    connected: bool
    calendar_id: str | None = None
    connected_at: datetime | None = None
    message: str


class DashboardResponse(BaseModel):
    app_name: str
    timezone: str
    connection: GoogleConnectionStatus
    notification: NotificationSettings
    rules: RuleSettings
    brief: DailyBrief | None = None
    events: list[TodayEvent] = Field(default_factory=list)


class RefreshResult(BaseModel):
    fetched_count: int
    important_count: int
    pushed_device_count: int
    message: str
