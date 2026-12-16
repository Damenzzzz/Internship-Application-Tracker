from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import ChecklistItem
from backend.schemas.checklist import ChecklistItemCreate, ChecklistItemUpdate
from backend.services.applications import get_application
from backend.services.errors import ConflictError, NotFoundError

MAX_ITEMS = 20
NOT_FOUND_MESSAGE = "Checklist item not found."


def list_items(db: Session, user_id: int, application_id: int) -> list[ChecklistItem]:
    get_application(db, user_id, application_id)
    query = select(ChecklistItem).where(ChecklistItem.application_id == application_id).order_by(ChecklistItem.id)
    return list(db.scalars(query))


def get_item(db: Session, user_id: int, application_id: int, item_id: int) -> ChecklistItem:
    get_application(db, user_id, application_id, lock=True)
    item = db.scalars(
        select(ChecklistItem).where(ChecklistItem.id == item_id, ChecklistItem.application_id == application_id)
    ).first()
    if item is None:
        db.rollback()
        raise NotFoundError(NOT_FOUND_MESSAGE)
    return item


def ensure_unique_label(db: Session, application_id: int, label: str, item_id: int | None = None) -> None:
    query = select(ChecklistItem.id).where(
        ChecklistItem.application_id == application_id,
        func.lower(ChecklistItem.label) == label.lower(),
    )
    if item_id is not None:
        query = query.where(ChecklistItem.id != item_id)
    if db.scalar(query.limit(1)) is not None:
        db.rollback()
        raise ConflictError(f"“{label}” is already on this checklist.")


def add_item(db: Session, user_id: int, application_id: int, data: ChecklistItemCreate) -> ChecklistItem:
    get_application(db, user_id, application_id, lock=True)
    count = db.scalar(select(func.count()).select_from(ChecklistItem).where(ChecklistItem.application_id == application_id))
    if count >= MAX_ITEMS:
        db.rollback()
        raise ConflictError(f"A checklist can hold up to {MAX_ITEMS} items.")
    ensure_unique_label(db, application_id, data.label)
    item = ChecklistItem(application_id=application_id, label=data.label)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_item(
    db: Session, user_id: int, application_id: int, item_id: int, data: ChecklistItemUpdate
) -> ChecklistItem:
    item = get_item(db, user_id, application_id, item_id)
    changes = data.model_dump(exclude_unset=True)
    if "label" in changes:
        ensure_unique_label(db, application_id, changes["label"], item.id)
    for field, value in changes.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


def delete_item(db: Session, user_id: int, application_id: int, item_id: int) -> None:
    item = get_item(db, user_id, application_id, item_id)
    db.delete(item)
    db.commit()
