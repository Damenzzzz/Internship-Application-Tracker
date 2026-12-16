from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from backend.models import Application, StatusHistory
from backend.schemas.applications import ApplicationCreate, ApplicationUpdate
from backend.services.errors import ConflictError, NotFoundError

INITIAL_STATUS = "Planned"

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "Planned": frozenset({"Applied"}),
    "Applied": frozenset({"Interview", "Rejected"}),
    "Interview": frozenset({"Offer", "Rejected"}),
    "Offer": frozenset({"Accepted", "Declined"}),
    "Accepted": frozenset(),
    "Declined": frozenset(),
    "Rejected": frozenset(),
}

NOT_FOUND_MESSAGE = "Application not found."


def is_transition_allowed(current: str, target: str) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


PRIORITY_RANK = case({"Dream": 0, "Target": 1, "Backup": 2}, value=Application.priority, else_=3)

SORT_ORDERS = {
    "deadline": (Application.deadline, Application.id),
    "updated": (Application.updated_at.desc(), Application.id.desc()),
    "company": (func.lower(Application.company), Application.id),
    "priority": (PRIORITY_RANK, Application.deadline, Application.id),
}


def search_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_applications(
    db: Session,
    user_id: int,
    status: str | None = None,
    search: str | None = None,
    sort: str = "deadline",
) -> list[Application]:
    query = select(Application).where(Application.user_id == user_id)
    if status is not None:
        query = query.where(Application.status == status)
    if search:
        pattern = search_pattern(search)
        query = query.where(
            or_(
                Application.company.ilike(pattern, escape="\\"),
                Application.position.ilike(pattern, escape="\\"),
            )
        )
    query = query.order_by(*SORT_ORDERS[sort])
    return list(db.scalars(query))


def get_application(db: Session, user_id: int, application_id: int, *, lock: bool = False) -> Application:
    query = select(Application).where(Application.id == application_id, Application.user_id == user_id)
    if lock:
        query = query.with_for_update()
    application = db.scalars(query).first()
    if application is None:
        raise NotFoundError(NOT_FOUND_MESSAGE)
    return application


def record_status(db: Session, application: Application, from_status: str | None, to_status: str) -> None:
    db.add(StatusHistory(application=application, from_status=from_status, to_status=to_status))


def create_application(db: Session, user_id: int, data: ApplicationCreate) -> Application:
    application = Application(
        user_id=user_id,
        company=data.company,
        position=data.position,
        deadline=data.deadline,
        notes=data.notes,
        priority=data.priority,
        website=data.website,
        status=INITIAL_STATUS,
    )
    db.add(application)
    record_status(db, application, None, INITIAL_STATUS)
    db.commit()
    db.refresh(application)
    return application


def update_application(db: Session, user_id: int, application_id: int, data: ApplicationUpdate) -> Application:
    application = get_application(db, user_id, application_id, lock=True)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(application, field, value)
    db.commit()
    db.refresh(application)
    return application


def delete_application(db: Session, user_id: int, application_id: int) -> None:
    application = get_application(db, user_id, application_id, lock=True)
    db.delete(application)
    db.commit()


def change_status(db: Session, user_id: int, application_id: int, target: str) -> Application:
    application = get_application(db, user_id, application_id, lock=True)
    current = application.status
    if not is_transition_allowed(current, target):
        db.rollback()
        raise ConflictError(f"Status cannot change from {current} to {target}.")
    application.status = target
    record_status(db, application, current, target)
    db.commit()
    db.refresh(application)
    return application


def list_history(db: Session, user_id: int, application_id: int) -> list[StatusHistory]:
    get_application(db, user_id, application_id)
    query = (
        select(StatusHistory)
        .where(StatusHistory.application_id == application_id)
        .order_by(StatusHistory.changed_at, StatusHistory.id)
    )
    return list(db.scalars(query))
