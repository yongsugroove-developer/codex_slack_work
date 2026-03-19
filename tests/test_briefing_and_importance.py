from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.schemas import NotificationSettings, RuleSettings, TodayEvent
from app.services.briefing import build_daily_brief
from app.services.importance import score_event


def make_event(title: str, hour: int, attendees: int = 0, location: str = "") -> TodayEvent:
    tz = ZoneInfo("Asia/Seoul")
    start_at = datetime(2026, 3, 19, hour, 0, tzinfo=tz)
    end_at = datetime(2026, 3, 19, hour + 1, 0, tzinfo=tz)
    return TodayEvent(
        external_id=f"event-{title}",
        provider="google",
        title=title,
        start_at=start_at,
        end_at=end_at,
        location=location,
        attendees_count=attendees,
        is_all_day=False,
        score=0,
        reasons=[],
    )


def test_score_event_adds_points_for_keyword_attendees_and_location() -> None:
    rules = RuleSettings(keywords=["발표"], attendee_threshold=3, score_threshold=4, early_hour=10)
    event = make_event("팀 발표", hour=9, attendees=5, location="회의실 A")

    scored = score_event(event, rules)

    assert scored.score >= 7
    assert "중요 키워드 일치: 발표" in scored.reasons
    assert "참석자 3명 이상" in scored.reasons


def test_build_daily_brief_uses_only_events_above_threshold() -> None:
    rules = RuleSettings(keywords=["발표"], attendee_threshold=3, score_threshold=4, early_hour=10)
    notification = NotificationSettings(morning_notification_time="07:00", summary_limit=2)

    important = score_event(make_event("팀 발표", hour=9, attendees=5, location="회의실 A"), rules)
    normal = score_event(make_event("점심", hour=12, attendees=1), rules)

    brief = build_daily_brief(date(2026, 3, 19), [important, normal], rules, notification)

    assert brief.important_event_count == 1
    assert brief.total_event_count == 2
    assert len(brief.important_events) == 1
    assert brief.important_events[0].title == "팀 발표"
    assert "오늘 중요한 일정 1건" in brief.summary_text
