from collections import Counter
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from backend.models import Application, StatusHistory

FUNNEL_STAGES = ("Applied", "Interview", "Offer", "Accepted")
WEEKS = 8


def build_analytics(db: Session, user_id: int, today: date | None = None) -> dict:
    today = today or datetime.now(UTC).date()
    first_week = today - timedelta(days=today.weekday() + 7 * (WEEKS - 1))
    owned = StatusHistory.application.has(Application.user_id == user_id)

    total = db.scalar(select(func.count()).where(Application.user_id == user_id))
    reached = dict(db.execute(
        select(StatusHistory.to_status, func.count(distinct(StatusHistory.application_id)))
        .where(owned, StatusHistory.to_status.in_(FUNNEL_STAGES))
        .group_by(StatusHistory.to_status)
    ).all())
    sent = db.scalars(
        select(StatusHistory.changed_at).where(
            owned,
            StatusHistory.to_status == "Applied",
            StatusHistory.changed_at >= datetime.combine(first_week, time.min, UTC),
        )
    )
    per_week = Counter((moment.astimezone(UTC).date() - first_week).days // 7 for moment in sent)

    return {
        "total": total,
        "funnel": [{"stage": stage, "count": reached.get(stage, 0)} for stage in FUNNEL_STAGES],
        "weekly": [
            {"week_start": first_week + timedelta(weeks=index), "count": per_week.get(index, 0)}
            for index in range(WEEKS)
        ],
    }
