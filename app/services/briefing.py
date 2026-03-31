from __future__ import annotations

from datetime import date

from app.schemas import DailyBrief, NotificationSettings, RuleSettings, TodayEvent


def build_daily_brief(
    target_day: date,
    events: list[TodayEvent],
    rules: RuleSettings,
    notification: NotificationSettings,
) -> DailyBrief:
    """Create a concise morning brief for the dashboard and push notification."""

    important_events = [event for event in events if event.score >= rules.score_threshold]
    limited_events = important_events[: notification.summary_limit]

    if not events:
        summary = "오늘 등록된 일정이 없습니다. 집중 작업 블록을 직접 확보해보세요."
        mission_level = "clear"
    elif not important_events:
        summary = (
            f"오늘 일정은 {len(events)}건입니다. 아직 중요도 기준 "
            f"{rules.score_threshold}점을 넘는 일정은 없습니다."
        )
        mission_level = "steady"
    else:
        event_labels = [
            f"{event.start_at.strftime('%H:%M')} {event.title}"
            for event in limited_events
        ]
        summary = (
            f"오늘 중요한 일정 {len(important_events)}건이 있습니다. "
            f"{', '.join(event_labels)}부터 준비하세요."
        )
        mission_level = "busy" if len(important_events) >= 3 else "focus"

    return DailyBrief(
        brief_date=target_day,
        summary_text=summary,
        mission_level=mission_level,
        important_event_count=len(important_events),
        total_event_count=len(events),
        important_events=limited_events,
    )
