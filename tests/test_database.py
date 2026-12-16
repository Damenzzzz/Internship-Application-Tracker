import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from argon2 import PasswordHasher
from dotenv import dotenv_values
from sqlalchemy import create_engine, delete, func, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

if not (os.getenv("TEST_DATABASE_URL") or dotenv_values().get("TEST_DATABASE_URL")):
    pytest.skip("TEST_DATABASE_URL is required for database tests", allow_module_level=True)

from backend.models import (
    APPLICATION_STATUSES,
    Application,
    Base,
    ChecklistItem,
    Interview,
    StatusHistory,
    User,
)
from scripts.seed_demo import seed

TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]
development_url = os.getenv("DATABASE_URL")
if not development_url:
    pytest.fail("DATABASE_URL is required to verify test database isolation")

development = make_url(development_url)
test_url = make_url(TEST_DATABASE_URL)
if (development.host, development.port, development.database) == (
    test_url.host, test_url.port, test_url.database
):
    pytest.fail("TEST_DATABASE_URL must point to a separate database from DATABASE_URL")
if not development.database or not test_url.database or development.database == test_url.database:
    pytest.fail("DATABASE_URL and TEST_DATABASE_URL must specify different database names")
engine = create_engine(test_url)
config = Config("alembic.ini")
config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL.replace("%", "%%"))
password = secrets.token_urlsafe(16)
password_hash = PasswordHasher().hash(password)
tables = {"users", "applications", "status_history", "checklist_items", "interviews"}


@pytest.fixture(scope="module", autouse=True)
def schema():
    command.downgrade(config, "base")
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS status_history, applications, users, alembic_version"))
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def session(schema):
    with Session(engine) as db:
        yield db
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, applications, status_history RESTART IDENTITY CASCADE"))


def add_user(session, email="other@example.com"):
    user = User(email=email, password_hash=password_hash)
    session.add(user)
    session.flush()
    return user


def add_application(session):
    app = Application(user=add_user(session), company="Quillfern Logic",
                      position="Data Intern", deadline=date.today())
    session.add(app)
    session.flush()
    return app


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_migrations_upgrade_downgrade_upgrade():
    assert tables <= set(inspect(engine).get_table_names())
    command.downgrade(config, "base")
    assert tables.isdisjoint(inspect(engine).get_table_names())
    command.upgrade(config, "head")
    assert tables <= set(inspect(engine).get_table_names())


def test_models_match_migrations():
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


def test_email_unique_and_normalised(session):
    add_user(session, "  Ava.Demo@Example.COM ")
    assert session.scalar(select(User.email)) == "ava.demo@example.com"
    with pytest.raises(IntegrityError), session.begin_nested():
        add_user(session, "ava.demo@example.com")
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(text("INSERT INTO users (email, password_hash) VALUES ('OTHER@example.com', :hash)"),
                        {"hash": password_hash})


def test_profile_columns_default_empty_and_year_is_checked(session):
    user = add_user(session)
    assert (user.full_name, user.university, user.major, user.target_role, user.graduation_year) == (
        "", "", "", "", None,
    )
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(text("UPDATE users SET graduation_year = 1900 WHERE id = :id"), {"id": user.id})


def test_status_check_rejects_unknown_value(session):
    user = add_user(session)
    with pytest.raises(IntegrityError):
        session.execute(text(
            "INSERT INTO applications (user_id, company, position, deadline, status) "
            "VALUES (:owner, 'Quillfern Logic', 'Intern', CURRENT_DATE, 'Pending')"
        ), {"owner": user.id})


def test_priority_defaults_to_target_and_rejects_unknown_value(session):
    user = add_user(session)
    priority = session.execute(text(
        "INSERT INTO applications (user_id, company, position, deadline) "
        "VALUES (:owner, 'Quillfern Logic', 'Intern', CURRENT_DATE) RETURNING priority"
    ), {"owner": user.id}).scalar_one()
    assert priority == "Target"
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(text(
            "INSERT INTO applications (user_id, company, position, deadline, priority) "
            "VALUES (:owner, 'Quillfern Logic', 'Intern', CURRENT_DATE, 'Urgent')"
        ), {"owner": user.id})


def test_website_defaults_to_empty_and_accepts_only_hosts(session):
    user = add_user(session)
    insert = text(
        "INSERT INTO applications (user_id, company, position, deadline, website) "
        "VALUES (:owner, 'Quillfern Logic', 'Intern', CURRENT_DATE, :website) RETURNING website"
    )
    assert session.execute(insert, {"owner": user.id, "website": ""}).scalar_one() == ""
    assert session.execute(insert, {"owner": user.id, "website": "careers.kaspi.kz"}).scalar_one() == "careers.kaspi.kz"
    for invalid in ("Example.com", "https://example.com", "example.com/jobs", "localhost"):
        with pytest.raises(IntegrityError), session.begin_nested():
            session.execute(insert, {"owner": user.id, "website": invalid})


def test_required_fields_and_limits(session):
    user = add_user(session)
    values = dict(user_id=user.id, company="Quillfern Logic", position="Intern", deadline=date.today())
    for invalid in (dict(deadline=None), dict(company=" "), dict(position=" "), dict(notes="x" * 2001)):
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(Application(**(values | invalid)))
            session.flush()
    row = session.execute(text(
        "INSERT INTO applications (user_id, company, position, deadline) "
        "VALUES (:user_id, :company, :position, :deadline) RETURNING notes, status"
    ), values).one()
    assert tuple(row) == ("", "Planned")


def test_history_rejects_same_status_and_unknown_status(session):
    app = add_application(session)
    for old, new in (("Applied", "Applied"), ("Pending", "Applied"), ("Planned", "Pending")):
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(StatusHistory(application_id=app.id, from_status=old, to_status=new))
            session.flush()


def test_cascade_delete_user_removes_applications_and_history(session):
    app = add_application(session)
    session.add(StatusHistory(application_id=app.id, to_status="Planned"))
    session.flush()
    assert count(session, StatusHistory) == 1
    session.execute(delete(User).where(User.id == app.user_id))
    assert count(session, Application) == count(session, StatusHistory) == 0


def test_checklist_label_required_and_removed_with_application(session):
    app = add_application(session)
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(ChecklistItem(application_id=app.id, label="  "))
        session.flush()
    session.add(ChecklistItem(application_id=app.id, label="CV"))
    session.flush()
    assert session.scalar(select(ChecklistItem.done)) is False
    session.execute(delete(Application).where(Application.id == app.id))
    assert count(session, ChecklistItem) == 0


def test_interview_kind_checked_and_removed_with_application(session):
    app = add_application(session)
    when = datetime(2027, 1, 20, 9, 0, tzinfo=UTC)
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(Interview(application_id=app.id, scheduled_at=when, kind="Coffee chat"))
        session.flush()
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(Interview(application_id=app.id, scheduled_at=when, kind="HR", notes="x" * 1001))
        session.flush()
    session.add(Interview(application_id=app.id, scheduled_at=when, kind="HR"))
    session.flush()
    assert session.execute(select(Interview.interviewer, Interview.location)).one() == ("", "")
    session.execute(delete(User).where(User.id == app.user_id))
    assert count(session, Interview) == 0


def test_failed_transaction_leaves_no_partial_rows(session):
    with pytest.raises(IntegrityError), session.begin():
        app = add_application(session)
        assert count(session, Application) == 1
        session.add(StatusHistory(application_id=app.id, to_status="Pending"))
        session.flush()
    assert count(session, Application) == count(session, StatusHistory) == 0


def test_seed_creates_two_accounts_with_valid_histories(session):
    transitions = {
        "Planned": {"Applied"},
        "Applied": {"Interview", "Rejected"},
        "Interview": {"Offer", "Rejected"},
        "Offer": {"Accepted", "Declined"},
    }
    seed(session, password)
    now = datetime.now(UTC)
    ava, ben = session.scalars(select(User).order_by(User.email)).all()
    assert (ava.email, ben.email) == ("ava.demo@example.com", "ben.demo@example.com")
    assert (ava.full_name, ben.full_name) == ("Ava Demo", "Ben Demo")
    assert len(ava.applications) == 11
    assert {app.status for app in ava.applications} == set(APPLICATION_STATUSES)
    assert sorted(app.status for app in ben.applications) == ["Applied", "Interview", "Planned"]
    assert {app.priority for app in ava.applications} == {"Dream", "Target", "Backup"}
    assert count(session, ChecklistItem) == 13
    assert session.scalar(select(func.count()).where(ChecklistItem.done)) == 8
    assert count(session, Interview) == 7
    assert session.scalar(select(func.count()).where(Interview.scheduled_at > now)) == 2
    for interview in session.scalars(select(Interview)):
        assert interview.application.status != "Planned"
    for user in (ava, ben):
        for app in user.applications:
            first = app.history[0]
            assert (first.from_status, first.to_status, first.changed_at) == (None, "Planned", app.created_at)
            assert user.created_at <= app.created_at <= app.updated_at <= now
            for previous, current in zip(app.history, app.history[1:]):
                assert previous.changed_at < current.changed_at
                assert current.from_status == previous.to_status
                assert current.to_status in transitions[current.from_status]
                if current.to_status == "Applied":
                    assert current.changed_at.astimezone(UTC).date() <= app.deadline
            assert app.status == app.history[-1].to_status
            assert app.updated_at == app.history[-1].changed_at
            assert app.updated_at.astimezone(UTC).strftime("%H:%M") == f"09:{25 + 5 * len(app.history)}"


def test_seed_is_idempotent_and_reset_is_scoped(session):
    seed(session, password)
    with session.begin():
        original = set(session.scalars(select(User.id)))
        other_id = add_user(session).id
    seed(session, password)
    with session.begin():
        assert set(session.scalars(select(User.id))) == original | {other_id}
        assert count(session, Application) == 14
    seed(session, password, reset=True)
    assert count(session, User) == 3
    assert session.get(User, other_id).email == "other@example.com"
    assert original.isdisjoint(session.scalars(select(User.id)))
    assert count(session, Application) == 14
    assert count(session, StatusHistory) == 37


def test_seed_password_is_argon2id(session):
    seed(session, password)
    hashes = session.scalars(select(User.password_hash)).all()
    assert len(hashes) == 2
    for stored in hashes:
        assert stored.startswith("$argon2id$")
        assert PasswordHasher().verify(stored, password)


def test_seed_uses_planned_demo_companies(session):
    seed(session, password)
    rows = session.execute(
        select(User.email, Application.company).join(Application.user)
    ).all()
    companies = {email: {company for mail, company in rows if mail == email} for email, _ in rows}
    assert companies["ava.demo@example.com"] == {
        "Bluepeak Labs", "Kestrel Robotics", "Lumenfield Health", "Orchard Ledger",
        "Saltmarsh Studio", "Tidewater Freight", "Fernhill Energy", "Quillstone Software",
        "Marigold Mobility", "Ridgeway Data", "Harborpine Media",
    }
    assert companies["ben.demo@example.com"] == {
        "Granitegate Security", "Bluepeak Labs", "Kestrel Robotics",
    }


def test_concurrent_seeds_create_one_set(session):
    def run_seed(_):
        with Session(engine) as worker:
            seed(worker, password)

    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(run_seed, range(2)))
    assert count(session, User) == 2
    assert count(session, Application) == 14
    assert count(session, StatusHistory) == 37
