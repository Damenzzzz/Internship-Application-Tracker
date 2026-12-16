from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints, field_serializer, field_validator

from backend.schemas.applications import as_utc
from backend.schemas.common import StrictRequest

ChecklistLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class ChecklistItemCreate(StrictRequest):
    label: ChecklistLabel


class ChecklistItemUpdate(StrictRequest):
    label: ChecklistLabel | None = None
    done: StrictBool | None = None

    @field_validator("label", "done", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null; omit it to keep the current value.")
        return value


class ChecklistItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    done: bool
    created_at: datetime

    @field_serializer("created_at")
    def serialise_utc(self, value: datetime) -> datetime:
        return as_utc(value)
