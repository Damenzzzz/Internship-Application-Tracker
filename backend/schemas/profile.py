from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_serializer, field_validator

from backend.schemas.applications import as_utc
from backend.schemas.auth import Password
from backend.schemas.common import StrictRequest

ProfileText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
GraduationYear = Annotated[int, Field(ge=1990, le=2100, strict=True)]


class ProfileUpdate(StrictRequest):
    full_name: ProfileText | None = None
    university: ProfileText | None = None
    major: ProfileText | None = None
    target_role: ProfileText | None = None
    graduation_year: GraduationYear | None = None

    @field_validator("full_name", "university", "major", "target_role", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null; send an empty string to clear it.")
        return value


class PasswordChange(StrictRequest):
    current_password: Annotated[str, Field(min_length=1, max_length=128)]
    new_password: Password


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    university: str
    major: str
    graduation_year: int | None
    target_role: str
    created_at: datetime

    @field_serializer("created_at")
    def serialise_utc(self, value: datetime) -> datetime:
        return as_utc(value)
