import os
import secrets
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent

load_dotenv(ROOT_DIR / ".env")

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
DEVELOPMENT_DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def is_safe_test_database(test_url: str, development_url: str) -> bool:
    if not test_url or test_url == development_url:
        return False
    if development_url and make_url(test_url) == make_url(development_url):
        return False
    return "test" in (make_url(test_url).database or "")


if TEST_DATABASE_URL:
    if not is_safe_test_database(TEST_DATABASE_URL, DEVELOPMENT_DATABASE_URL):
        raise pytest.UsageError(
            "TEST_DATABASE_URL must point to a separate database whose name contains 'test' "
            "and must differ from DATABASE_URL. Refusing to touch the development database."
        )
    os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
    os.environ["ANTHROPIC_API_KEY"] = ""


def require_test_database() -> None:
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set; API tests need a separate PostgreSQL database.")


@pytest.fixture(scope="session")
def migrated_engine():
    require_test_database()
    from alembic import command
    from alembic.config import Config
    config = Config(str(ROOT_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL.replace("%", "%%"))
    command.upgrade(config, "head")
    engine = create_engine(TEST_DATABASE_URL)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def clean_db(migrated_engine) -> Iterator[None]:
    from sqlalchemy import text

    def truncate() -> None:
        with migrated_engine.begin() as connection:
            connection.execute(text("TRUNCATE users, applications, status_history RESTART IDENTITY CASCADE"))

    truncate()
    yield
    truncate()


@pytest.fixture
def db_session(clean_db, migrated_engine):
    with Session(migrated_engine, autoflush=False, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client(clean_db, migrated_engine, monkeypatch):
    from fastapi.testclient import TestClient

    from backend.database import get_db
    from backend.main import app

    def test_db():
        with Session(migrated_engine, autoflush=False, expire_on_commit=False) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, test_db)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def register_and_login(client) -> Callable[[str, str], dict[str, str]]:
    def create(email: str, password: str = "correct-horse-42") -> dict[str, str]:
        response = client.post("/api/auth/register", json={"email": email, "password": password})
        assert response.status_code == 201, response.text
        response = client.post("/api/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return create
