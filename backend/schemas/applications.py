import re
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    StringConstraints,
    field_serializer,
    field_validator,
)

from backend.models import APPLICATION_PRIORITIES, APPLICATION_STATUSES
from backend.schemas.common import StrictRequest

ApplicationStatus = Literal[APPLICATION_STATUSES]
ApplicationPriority = Literal[APPLICATION_PRIORITIES]
ApplicationSort = Literal["deadline", "updated", "company", "priority"]
CompanyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
PositionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
NotesText = Annotated[str, StringConstraints(max_length=2000)]
ISO_DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def require_iso_date(value: object) -> object:
    if isinstance(value, date):
        return value
    if isinstance(value, str) and ISO_DATE_PATTERN.fullmatch(value):
        return value
    raise ValueError("Deadline must be a date in YYYY-MM-DD format.")


Deadline = Annotated[date, BeforeValidator(require_iso_date)]


class ApplicationCreate(StrictRequest):
    company: CompanyText
    position: PositionText
    deadline: Deadline
    notes: NotesText = ""
    priority: ApplicationPriority = "Target"


class ApplicationUpdate(StrictRequest):
    company: CompanyText | None = None
    position: PositionText | None = None
    deadline: Deadline | None = None
    notes: NotesText | None = None
    priority: ApplicationPriority | None = None

    @field_validator("company", "position", "deadline", "notes", "priority", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null; omit it to keep the current value.")
        return value


class StatusChange(StrictRequest):
    status: ApplicationStatus


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    position: str
    deadline: date
    notes: str
    status: ApplicationStatus
    priority: ApplicationPriority
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialise_utc(self, value: datetime) -> datetime:
        return as_utc(value)


class HistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    changed_at: datetime

    @field_serializer("changed_at")
    def serialise_utc(self, value: datetime) -> datetime:
        return as_utc(value)


class NextMoveResponse(BaseModel):
    advice: str
    source: Literal["claude", "rules"]
