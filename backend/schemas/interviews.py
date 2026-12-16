from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, field_serializer, field_validator

from backend.models import INTERVIEW_KINDS
from backend.schemas.applications import ApplicationStatus, as_utc
from backend.schemas.common import StrictRequest

InterviewKind = Literal[INTERVIEW_KINDS]
InterviewerText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
LocationText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
InterviewNotes = Annotated[str, StringConstraints(max_length=1000)]


class InterviewCreate(StrictRequest):
    scheduled_at: AwareDatetime
    kind: InterviewKind
    interviewer: InterviewerText = ""
    location: LocationText = ""
    notes: InterviewNotes = ""


class InterviewUpdate(StrictRequest):
    scheduled_at: AwareDatetime | None = None
    kind: InterviewKind | None = None
    interviewer: InterviewerText | None = None
    location: LocationText | None = None
    notes: InterviewNotes | None = None

    @field_validator("scheduled_at", "kind", "interviewer", "location", "notes", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null; omit it to keep the current value.")
        return value


class InterviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    scheduled_at: datetime
    kind: InterviewKind
    interviewer: str
    location: str
    notes: str
    created_at: datetime

    @field_serializer("scheduled_at", "created_at")
    def serialise_utc(self, value: datetime) -> datetime:
        return as_utc(value)


class UpcomingInterviewResponse(BaseModel):
    id: int
    application_id: int
    company: str
    position: str
    status: ApplicationStatus
    scheduled_at: datetime
    kind: InterviewKind
    location: str

    @field_serializer("scheduled_at")
    def serialise_utc(self, value: datetime) -> datetime:
        return as_utc(value)
