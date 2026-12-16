import os
from dataclasses import dataclass

from dotenv import load_dotenv

MIN_JWT_SECRET_LENGTH = 32


@dataclass(frozen=True)
class Settings:
    jwt_secret: str
    jwt_algorithm: str
    jwt_expire_minutes: int
    anthropic_api_key: str
    anthropic_model: str
    advice_timeout_seconds: float


def load_settings() -> Settings:
    load_dotenv()
    jwt_secret = os.environ.get("JWT_SECRET", "").strip()
    if len(jwt_secret) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            "JWT_SECRET must be set to a random value of at least 32 characters. "
            'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )
    expire_minutes = int(os.environ.get("JWT_EXPIRE_MINUTES", "60"))
    if not 1 <= expire_minutes <= 1440:
        raise RuntimeError("JWT_EXPIRE_MINUTES must be between 1 and 1440.")
    return Settings(
        jwt_secret=jwt_secret,
        jwt_algorithm="HS256",
        jwt_expire_minutes=expire_minutes,
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
        anthropic_model=os.environ.get("ANTHROPIC_MODEL", "").strip(),
        advice_timeout_seconds=8.0,
    )


settings = load_settings()
