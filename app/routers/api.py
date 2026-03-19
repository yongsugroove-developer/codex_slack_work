from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request

from app.repository import DEFAULT_USER_ID
from app.schemas import (
    DashboardResponse,
    DeviceTokenCreate,
    GoogleConnectionStatus,
    NotificationSettings,
    RefreshResult,
    RuleSettings,
)
from app.services.briefing import build_daily_brief
from app.services.mission import MissionServiceError

router = APIRouter(prefix="/api", tags=["api"])


def _dashboard_payload(request: Request) -> DashboardResponse:
    settings = request.app.state.settings
    repository = request.app.state.repository
    timezone_name = repository.get_user_timezone(DEFAULT_USER_ID)
    now = datetime.now(ZoneInfo(timezone_name))

    rules = repository.get_rule_settings(DEFAULT_USER_ID)
    notification = repository.get_notification_settings(DEFAULT_USER_ID)
    events = repository.get_events_for_day(now.date(), DEFAULT_USER_ID)
    brief = repository.get_daily_brief(now.date(), DEFAULT_USER_ID)
    if brief is None:
        brief = build_daily_brief(now.date(), events, rules, notification)

    connection = repository.get_google_connection(DEFAULT_USER_ID)
    status = GoogleConnectionStatus(
        connected=connection is not None,
        calendar_id=connection["calendar_id"] if connection else None,
        connected_at=datetime.fromisoformat(connection["connected_at"]) if connection else None,
        message="Google Calendar가 연결되었습니다." if connection else "Google Calendar 연결이 필요합니다.",
    )
    return DashboardResponse(
        app_name=settings.app_name,
        timezone=timezone_name,
        connection=status,
        notification=notification,
        rules=rules,
        brief=brief,
        events=events,
    )


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(request: Request) -> DashboardResponse:
    return _dashboard_payload(request)


@router.put("/settings/rules", response_model=RuleSettings)
def update_rule_settings(payload: RuleSettings, request: Request) -> RuleSettings:
    repository = request.app.state.repository
    updated = repository.update_rule_settings(payload, DEFAULT_USER_ID)
    return updated


@router.put("/settings/notification", response_model=NotificationSettings)
def update_notification_settings(payload: NotificationSettings, request: Request) -> NotificationSettings:
    repository = request.app.state.repository
    updated = repository.update_notification_settings(payload, DEFAULT_USER_ID)
    return updated


@router.post("/devices/register")
def register_device(payload: DeviceTokenCreate, request: Request) -> dict[str, str | int]:
    repository = request.app.state.repository
    token_count = repository.upsert_device_token(payload.token, payload.platform, DEFAULT_USER_ID)
    return {
        "message": "안드로이드 디바이스 토큰이 등록되었습니다.",
        "activeDeviceCount": token_count,
    }


@router.post("/actions/refresh", response_model=RefreshResult)
def refresh_today_brief(request: Request) -> RefreshResult:
    mission_service = request.app.state.mission_service
    try:
        return mission_service.refresh_today_brief(DEFAULT_USER_ID)
    except MissionServiceError as error:
        detail = str(error)
        status_code = 400 if "먼저 연결" in detail else 502
        raise HTTPException(status_code=status_code, detail=detail) from error


@router.post("/internal/jobs/run-morning-briefs", response_model=RefreshResult)
def run_morning_briefs(request: Request, force: bool = False) -> RefreshResult:
    mission_service = request.app.state.mission_service
    try:
        if force:
            return mission_service.refresh_today_brief(DEFAULT_USER_ID)
        return mission_service.run_if_due(user_id=DEFAULT_USER_ID)
    except MissionServiceError as error:
        detail = str(error)
        status_code = 400 if "먼저 연결" in detail else 502
        raise HTTPException(status_code=status_code, detail=detail) from error
