from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Application, Interview
from backend.schemas.interviews import InterviewCreate, InterviewUpdate
from backend.services.applications import get_application
from backend.services.errors import ConflictError, NotFoundError

NOT_FOUND_MESSAGE = "Interview not found."
NOT_APPLIED_MESSAGE = "Interviews can be added once the application is Applied. Mark it as applied first."


def list_interviews(db: Session, user_id: int, application_id: int) -> list[Interview]:
    get_application(db, user_id, application_id)
    query = (
        select(Interview)
        .where(Interview.application_id == application_id)
        .order_by(Interview.scheduled_at, Interview.id)
    )
    return list(db.scalars(query))


def add_interview(db: Session, user_id: int, application_id: int, data: InterviewCreate) -> Interview:
    application = get_application(db, user_id, application_id, lock=True)
    if application.status == "Planned":
        db.rollback()
        raise ConflictError(NOT_APPLIED_MESSAGE)
    interview = Interview(application_id=application_id, **data.model_dump())
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview


def get_interview(db: Session, user_id: int, application_id: int, interview_id: int) -> Interview:
    get_application(db, user_id, application_id, lock=True)
    interview = db.scalars(
        select(Interview).where(Interview.id == interview_id, Interview.application_id == application_id)
    ).first()
    if interview is None:
        db.rollback()
        raise NotFoundError(NOT_FOUND_MESSAGE)
    return interview


def update_interview(
    db: Session, user_id: int, application_id: int, interview_id: int, data: InterviewUpdate
) -> Interview:
    interview = get_interview(db, user_id, application_id, interview_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(interview, field, value)
    db.commit()
    db.refresh(interview)
    return interview


def delete_interview(db: Session, user_id: int, application_id: int, interview_id: int) -> None:
    interview = get_interview(db, user_id, application_id, interview_id)
    db.delete(interview)
    db.commit()


def upcoming_interviews(db: Session, user_id: int, limit: int, now: datetime | None = None) -> list[dict]:
    moment = now or datetime.now(UTC)
    query = (
        select(Interview, Application)
        .join(Application, Interview.application_id == Application.id)
        .where(Application.user_id == user_id, Interview.scheduled_at >= moment)
        .order_by(Interview.scheduled_at, Interview.id)
        .limit(limit)
    )
    return [
        {
            "id": interview.id,
            "application_id": application.id,
            "company": application.company,
            "position": application.position,
            "status": application.status,
            "scheduled_at": interview.scheduled_at,
            "kind": interview.kind,
            "location": interview.location,
        }
        for interview, application in db.execute(query)
    ]
