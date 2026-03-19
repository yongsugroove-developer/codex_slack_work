from __future__ import annotations

from app.schemas import RuleSettings, TodayEvent


def score_event(event: TodayEvent, rules: RuleSettings) -> TodayEvent:
    """Return a scored event using transparent MVP rules."""

    score = 0
    reasons: list[str] = []
    lowered_title = event.title.casefold()

    keyword_hits = [keyword for keyword in rules.keywords if keyword.casefold() in lowered_title]
    if keyword_hits:
        score += 3
        reasons.append(f"중요 키워드 일치: {', '.join(keyword_hits)}")

    if event.attendees_count >= rules.attendee_threshold:
        score += 2
        reasons.append(f"참석자 {rules.attendee_threshold}명 이상")

    if event.start_at.hour < rules.early_hour and not event.is_all_day:
        score += 1
        reasons.append(f"오전 {rules.early_hour}시 이전 일정")

    if event.location:
        score += 1
        reasons.append("장소 정보 포함")

    duration_minutes = int((event.end_at - event.start_at).total_seconds() // 60)
    if duration_minutes >= 60 and not event.is_all_day:
        score += 1
        reasons.append("1시간 이상 일정")

    if event.is_all_day:
        score -= 1
        reasons.append("종일 일정 보정")

    return event.model_copy(update={"score": max(score, 0), "reasons": reasons})
