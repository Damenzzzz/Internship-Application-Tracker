from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from backend.schemas.common import StrictRequest

MAX_EMAIL_LENGTH = 254

Password = Annotated[str, Field(min_length=8, max_length=128)]


class Credentials(StrictRequest):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def normalise_email(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip().lower()
            if len(value) > MAX_EMAIL_LENGTH:
                raise ValueError(f"Email must be at most {MAX_EMAIL_LENGTH} characters.")
        return value


class RegisterRequest(Credentials):
    password: Password


class LoginRequest(Credentials):
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
