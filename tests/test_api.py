import os
import threading
import time
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from email.message import Message

import jwt
import pytest

if not os.environ.get("TEST_DATABASE_URL"):
    pytest.skip("TEST_DATABASE_URL is not set; API tests need a separate PostgreSQL database.", allow_module_level=True)

from argon2 import PasswordHasher
from backend.models import Application, StatusHistory, User
from sqlalchemy import func, select

from backend.config import settings
from backend.services import advice as advice_service
from backend.services import analytics as analytics_service
from backend.services import applications as application_service
from backend.services import logos as logo_service

PASSWORD = "correct-horse-42"


def application_payload(**overrides):
    payload = {
        "company": "Bluepeak Labs",
        "position": "Data Analyst Intern",
        "deadline": (date.today() + timedelta(days=10)).isoformat(),
        "notes": "Referral from the career fair.",
    }
    payload.update(overrides)
    return payload


def create_application(client, headers, **overrides):
    response = client.post("/api/applications", json=application_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def move_through(client, headers, application_id, statuses):
    for status in statuses:
        response = client.patch(f"/api/applications/{application_id}/status", json={"status": status}, headers=headers)
        assert response.status_code == 200, response.text
    return response.json()


def error_fields(response):
    return {tuple(item["loc"]) for item in response.json()["detail"]}


def history_count(db_session, application_id):
    db_session.expire_all()
    return db_session.scalar(
        select(func.count()).select_from(StatusHistory).where(StatusHistory.application_id == application_id)
    )


def test_register_creates_user_with_argon2id_hash(client, db_session):
    response = client.post("/api/auth/register", json={"email": "  Ava.Demo@Example.COM ", "password": PASSWORD})

    assert response.status_code == 201
    body = response.json()
    assert body == {"id": body["id"], "email": "ava.demo@example.com"}
    stored = db_session.scalars(select(User)).one()
    assert stored.password_hash.startswith("$argon2id$")
    assert PASSWORD not in stored.password_hash


def test_register_duplicate_email_returns_409(client):
    first = client.post("/api/auth/register", json={"email": "ava.demo@example.com", "password": PASSWORD})
    second = client.post("/api/auth/register", json={"email": "AVA.demo@example.com ", "password": PASSWORD})

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == {"detail": "This email is already registered."}


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"email": "not-an-email", "password": PASSWORD}, "email"),
        ({"email": "ava.demo@example.com", "password": "short"}, "password"),
        ({"email": "ava.demo@example.com", "password": "x" * 129}, "password"),
        ({"email": f"{'a' * 250}@example.com", "password": PASSWORD}, "email"),
        ({"email": "ava.demo@example.com", "password": PASSWORD, "role": "admin"}, "role"),
    ],
)
def test_register_rejects_invalid_input(client, payload, field):
    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 422
    assert ("body", field) in error_fields(response)


def test_login_returns_signed_jwt(client):
    client.post("/api/auth/register", json={"email": "ava.demo@example.com", "password": PASSWORD})

    response = client.post("/api/auth/login", json={"email": "Ava.Demo@example.com", "password": PASSWORD})

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    claims = jwt.decode(body["access_token"], settings.jwt_secret, algorithms=["HS256"])
    assert claims["sub"] == "1"
    assert claims["exp"] > claims["iat"]


def test_login_rejects_wrong_credentials(client):
    client.post("/api/auth/register", json={"email": "ava.demo@example.com", "password": PASSWORD})

    wrong_password = client.post("/api/auth/login", json={"email": "ava.demo@example.com", "password": "wrong-pass-1"})
    unknown_email = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json() == {"detail": "Incorrect email or password."}


def test_login_accepts_standard_argon2_hash_from_seed(client, db_session):
    db_session.add(User(email="ben.demo@example.com", password_hash=PasswordHasher().hash("demo-password-1")))
    db_session.commit()

    response = client.post("/api/auth/login", json={"email": "ben.demo@example.com", "password": "demo-password-1"})

    assert response.status_code == 200


def forge_token(secret, **claims):
    now = datetime.now(UTC)
    payload = {"sub": "1", "iat": now, "exp": now + timedelta(minutes=5)}
    payload.update(claims)
    return jwt.encode({key: value for key, value in payload.items() if value is not None}, secret, algorithm="HS256")


def test_protected_endpoints_reject_missing_or_invalid_tokens(client, register_and_login):
    register_and_login("ava.demo@example.com")
    past = datetime.now(UTC) - timedelta(minutes=10)
    invalid_headers = [
        {},
        {"Authorization": "Bearer not-a-jwt"},
        {"Authorization": "Basic YXZhOnNlY3JldA=="},
        {"Authorization": f"Bearer {forge_token('another-secret-that-is-long-enough-123')}"},
        {"Authorization": f"Bearer {forge_token(settings.jwt_secret, exp=past)}"},
        {"Authorization": f"Bearer {forge_token(settings.jwt_secret, sub=None)}"},
        {"Authorization": f"Bearer {forge_token(settings.jwt_secret, sub='999')}"},
        {"Authorization": f"Bearer {jwt.encode({'sub': '1'}, settings.jwt_secret, algorithm='HS256')}"},
    ]

    for headers in invalid_headers:
        response = client.get("/api/applications", headers=headers)
        assert response.status_code == 401, headers
        assert response.headers["www-authenticate"] == "Bearer"

    assert client.post("/api/applications", json=application_payload()).status_code == 401
    assert client.post("/api/applications/1/next-move").status_code == 401


def test_create_application_starts_planned_with_history_and_persists(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")

    created = create_application(client, headers, company="  Kestrel Robotics  ", notes="")

    assert created["status"] == "Planned"
    assert created["company"] == "Kestrel Robotics"
    assert created["notes"] == ""
    assert created["created_at"].endswith("Z")
    assert created["priority"] == "Target"
    assert set(created) == {
        "id", "company", "position", "deadline", "notes", "status", "priority", "website",
        "created_at", "updated_at",
    }
    assert created["website"] == ""
    history = client.get(f"/api/applications/{created['id']}/history", headers=headers).json()
    assert [(item["from_status"], item["to_status"]) for item in history] == [(None, "Planned")]

    from fastapi.testclient import TestClient

    from backend.main import app

    with TestClient(app) as fresh_client:
        reloaded = fresh_client.get(f"/api/applications/{created['id']}", headers=headers)
    assert reloaded.status_code == 200
    assert reloaded.json() == created


def test_create_application_defaults_notes(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    payload = application_payload()
    del payload["notes"]

    response = client.post("/api/applications", json=payload, headers=headers)

    assert response.status_code == 201
    assert response.json()["notes"] == ""


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"company": "   "}, "company"),
        ({"company": "x" * 121}, "company"),
        ({"position": ""}, "position"),
        ({"deadline": "10/01/2027"}, "deadline"),
        ({"deadline": "2027-02-30"}, "deadline"),
        ({"deadline": 1767225600}, "deadline"),
        ({"notes": "n" * 2001}, "notes"),
        ({"status": "Offer"}, "status"),
        ({"user_id": 2}, "user_id"),
    ],
)
def test_create_application_validates_fields(client, register_and_login, overrides, field):
    headers = register_and_login("ava.demo@example.com")

    response = client.post("/api/applications", json=application_payload(**overrides), headers=headers)

    assert response.status_code == 422
    assert ("body", field) in error_fields(response)


def test_create_application_requires_deadline(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    payload = application_payload()
    del payload["deadline"]

    response = client.post("/api/applications", json=payload, headers=headers)

    assert response.status_code == 422
    assert ("body", "deadline") in error_fields(response)


def test_list_is_sorted_by_deadline_and_filtered_on_server(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    later = create_application(client, headers, company="Orchard Ledger", deadline="2027-03-01")
    sooner = create_application(client, headers, company="Saltmarsh Studio", deadline="2027-01-15")
    move_through(client, headers, later["id"], ["Applied"])

    everything = client.get("/api/applications", headers=headers)
    applied = client.get("/api/applications", params={"status": "Applied"}, headers=headers)
    offers = client.get("/api/applications", params={"status": "Offer"}, headers=headers)
    unknown = client.get("/api/applications", params={"status": "applied"}, headers=headers)

    assert [item["id"] for item in everything.json()] == [sooner["id"], later["id"]]
    assert [item["id"] for item in applied.json()] == [later["id"]]
    assert offers.json() == []
    assert unknown.status_code == 422


def test_priority_is_validated_and_editable(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    dream = create_application(client, headers, priority="Dream")

    invalid = client.post("/api/applications", json=application_payload(priority="Urgent"), headers=headers)
    cleared = client.patch(f"/api/applications/{dream['id']}", json={"priority": None}, headers=headers)
    lowered = client.patch(f"/api/applications/{dream['id']}", json={"priority": "Backup"}, headers=headers)

    assert dream["priority"] == "Dream"
    assert invalid.status_code == 422
    assert ("body", "priority") in error_fields(invalid)
    assert cleared.status_code == 422
    assert lowered.status_code == 200
    assert lowered.json()["priority"] == "Backup"


@pytest.mark.parametrize(("entered", "stored"), [
    ("https://www.Stripe.com/jobs?team=data", "stripe.com"),
    ("careers.kaspi.kz", "careers.kaspi.kz"),
    ("http://example.org.", "example.org"),
    ("   ", ""),
])
def test_website_is_stored_as_a_host(client, register_and_login, entered, stored):
    headers = register_and_login("ava.demo@example.com")

    created = create_application(client, headers, website=entered)

    assert created["website"] == stored


@pytest.mark.parametrize("entered", [
    "not a site", "javascript:alert(1)", "ftp://example.com", "localhost", "https://", "10.0.0.1",
    "user@example.com", "example.com:8080", "-bad-.com", "пример.рф", "x" * 256,
])
def test_website_rejects_anything_but_a_domain(client, register_and_login, entered):
    headers = register_and_login("ava.demo@example.com")

    response = client.post("/api/applications", json=application_payload(website=entered), headers=headers)

    assert response.status_code == 422
    assert ("body", "website") in error_fields(response)


def test_website_can_be_changed_and_cleared(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers, website="stripe.com")
    path = f"/api/applications/{created['id']}"

    changed = client.patch(path, json={"website": "https://www.notion.so/careers"}, headers=headers)
    nulled = client.patch(path, json={"website": None}, headers=headers)
    cleared = client.patch(path, json={"website": ""}, headers=headers)

    assert changed.json()["website"] == "notion.so"
    assert nulled.status_code == 422
    assert cleared.status_code == 200
    assert cleared.json()["website"] == ""


def test_search_matches_company_or_position_and_escapes_wildcards(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    other = register_and_login("ben.demo@example.com")
    ledger = create_application(client, headers, company="Orchard Ledger", position="Backend Developer Intern")
    studio = create_application(client, headers, company="Saltmarsh Studio", position="Frontend Developer Intern")
    percent = create_application(client, headers, company="100% Labs", position="QA_Intern")
    create_application(client, other, company="Orchard Ledger", position="Backend Developer Intern")

    def search(text, **params):
        response = client.get("/api/applications", params={"q": text, **params}, headers=headers)
        assert response.status_code == 200, response.text
        return [item["id"] for item in response.json()]

    assert search("ledger") == [ledger["id"]]
    assert search("FRONTEND") == [studio["id"]]
    assert sorted(search("developer")) == sorted([ledger["id"], studio["id"]])
    assert search("%") == [percent["id"]]
    assert search("_") == [percent["id"]]
    assert len(search("   ")) == 3
    assert search("developer", status="Applied") == []
    too_long = client.get("/api/applications", params={"q": "x" * 121}, headers=headers)
    assert too_long.status_code == 422


def test_list_sort_options(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    backup = create_application(client, headers, company="bluepeak Labs", deadline="2027-01-10", priority="Backup")
    dream = create_application(client, headers, company="Tidewater Freight", deadline="2027-03-01", priority="Dream")
    target = create_application(client, headers, company="Kestrel Robotics", deadline="2027-02-01")
    client.patch(f"/api/applications/{backup['id']}", json={"notes": "Touched last."}, headers=headers)

    def ordered(sort):
        response = client.get("/api/applications", params={"sort": sort}, headers=headers)
        assert response.status_code == 200, response.text
        return [item["id"] for item in response.json()]

    assert ordered("deadline") == [backup["id"], target["id"], dream["id"]]
    assert ordered("company") == [backup["id"], target["id"], dream["id"]]
    assert ordered("priority") == [dream["id"], target["id"], backup["id"]]
    assert ordered("updated")[0] == backup["id"]
    assert client.get("/api/applications", params={"sort": "random"}, headers=headers).status_code == 422


def test_update_changes_only_sent_fields(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)

    response = client.patch(
        f"/api/applications/{created['id']}",
        json={"position": "Backend Developer Intern", "deadline": "2027-02-01"},
        headers=headers,
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["position"] == "Backend Developer Intern"
    assert updated["deadline"] == "2027-02-01"
    assert updated["company"] == created["company"]
    assert updated["notes"] == created["notes"]
    assert updated["status"] == "Planned"
    assert updated["updated_at"] >= created["updated_at"]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"company": None}, "company"),
        ({"notes": None}, "notes"),
        ({"company": " "}, "company"),
        ({"status": "Applied"}, "status"),
        ({"id": 5}, "id"),
    ],
)
def test_update_rejects_invalid_fields(client, register_and_login, body, field):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)

    response = client.patch(f"/api/applications/{created['id']}", json=body, headers=headers)

    assert response.status_code == 422
    assert ("body", field) in error_fields(response)
    assert client.get(f"/api/applications/{created['id']}", headers=headers).json() == created


def test_delete_removes_application_and_history(client, register_and_login, db_session):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)
    move_through(client, headers, created["id"], ["Applied"])

    response = client.delete(f"/api/applications/{created['id']}", headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/applications/{created['id']}", headers=headers).status_code == 404
    assert client.delete(f"/api/applications/{created['id']}", headers=headers).status_code == 404
    assert history_count(db_session, created["id"]) == 0


def test_full_status_path_records_history_in_order(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)

    final = move_through(client, headers, created["id"], ["Applied", "Interview", "Offer", "Accepted"])
    history = client.get(f"/api/applications/{created['id']}/history", headers=headers).json()

    assert final["status"] == "Accepted"
    assert [(item["from_status"], item["to_status"]) for item in history] == [
        (None, "Planned"),
        ("Planned", "Applied"),
        ("Applied", "Interview"),
        ("Interview", "Offer"),
        ("Offer", "Accepted"),
    ]
    changed = [item["changed_at"] for item in history]
    assert changed == sorted(changed)


@pytest.mark.parametrize(
    ("path", "forbidden"),
    [
        ([], "Offer"),
        ([], "Planned"),
        (["Applied"], "Accepted"),
        (["Applied", "Interview"], "Applied"),
        (["Applied", "Rejected"], "Interview"),
        (["Applied", "Interview", "Offer", "Declined"], "Accepted"),
    ],
)
def test_invalid_transition_returns_409_and_changes_nothing(client, register_and_login, db_session, path, forbidden):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)
    before = move_through(client, headers, created["id"], path) if path else created
    entries_before = history_count(db_session, created["id"])

    response = client.patch(f"/api/applications/{created['id']}/status", json={"status": forbidden}, headers=headers)

    assert response.status_code == 409
    assert response.json() == {"detail": f"Status cannot change from {before['status']} to {forbidden}."}
    assert client.get(f"/api/applications/{created['id']}", headers=headers).json()["status"] == before["status"]
    assert history_count(db_session, created["id"]) == entries_before


@pytest.mark.parametrize("body", [{"status": "Pending"}, {"status": "applied"}, {}, {"status": "Applied", "x": 1}])
def test_status_change_validates_body(client, register_and_login, body):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)

    response = client.patch(f"/api/applications/{created['id']}/status", json=body, headers=headers)

    assert response.status_code == 422


def test_status_change_and_history_are_atomic(client, register_and_login, db_session, monkeypatch):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)

    def broken_record(db, application, from_status, to_status):
        db.add(StatusHistory(application=application, from_status=from_status, to_status="Bogus"))

    monkeypatch.setattr(application_service, "record_status", broken_record)
    from fastapi.testclient import TestClient

    from backend.main import app

    with TestClient(app, raise_server_exceptions=False) as failing_client:
        response = failing_client.patch(
            f"/api/applications/{created['id']}/status", json={"status": "Applied"}, headers=headers
        )

    assert response.status_code == 500
    db_session.expire_all()
    assert db_session.get(Application, created["id"]).status == "Planned"
    assert history_count(db_session, created["id"]) == 1


def test_concurrent_status_change_waits_for_row_lock(client, register_and_login, db_session):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)
    move_through(client, headers, created["id"], ["Applied", "Interview", "Offer"])
    results = {}

    locked = application_service.get_application(db_session, 1, created["id"], lock=True)
    worker = threading.Thread(
        target=lambda: results.update(
            response=client.patch(
                f"/api/applications/{created['id']}/status", json={"status": "Declined"}, headers=headers
            )
        )
    )
    worker.start()
    time.sleep(0.5)
    assert worker.is_alive()
    locked.status = "Accepted"
    application_service.record_status(db_session, locked, "Offer", "Accepted")
    db_session.commit()
    worker.join(timeout=10)

    assert results["response"].status_code == 409
    assert results["response"].json()["detail"] == "Status cannot change from Accepted to Declined."
    history = client.get(f"/api/applications/{created['id']}/history", headers=headers).json()
    assert [item["to_status"] for item in history][-1] == "Accepted"
    assert len(history) == 5


def test_other_user_cannot_read_or_change_records(client, register_and_login, db_session):
    ava = register_and_login("ava.demo@example.com")
    ben = register_and_login("ben.demo@example.com")
    created = create_application(client, ava)
    app_id = created["id"]
    create_application(client, ben, company="Tidewater Freight")

    attempts = [
        client.get(f"/api/applications/{app_id}", headers=ben),
        client.patch(f"/api/applications/{app_id}", json={"notes": "taken over"}, headers=ben),
        client.patch(f"/api/applications/{app_id}/status", json={"status": "Applied"}, headers=ben),
        client.get(f"/api/applications/{app_id}/history", headers=ben),
        client.post(f"/api/applications/{app_id}/next-move", headers=ben),
        client.delete(f"/api/applications/{app_id}", headers=ben),
    ]

    for response in attempts:
        assert response.status_code == 404
        assert response.json() == {"detail": "Application not found."}
    assert [item["company"] for item in client.get("/api/applications", headers=ben).json()] == ["Tidewater Freight"]
    assert client.get(f"/api/applications/{app_id}", headers=ava).json() == created
    assert history_count(db_session, app_id) == 1


def test_unknown_application_returns_404(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")

    assert client.get("/api/applications/999", headers=headers).status_code == 404
    assert client.get("/api/applications/abc", headers=headers).status_code == 422


@pytest.mark.parametrize("status", ["Planned", "Applied", "Interview", "Offer", "Accepted", "Declined", "Rejected"])
@pytest.mark.parametrize("days", [-20, -1, 0, 2, 30])
def test_rule_based_advice_covers_every_stage(status, days):
    advice = advice_service.rule_based_advice(status, days)

    assert len(advice) > 40
    assert "Review this application" not in advice


def test_next_move_uses_rules_without_api_key(client, register_and_login, monkeypatch):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers, deadline=(date.today() + timedelta(days=2)).isoformat())

    def fail_if_called():
        raise AssertionError("The provider must not be called without an API key.")

    monkeypatch.setattr(advice_service, "create_chat_model", fail_if_called)
    response = client.post(f"/api/applications/{created['id']}/next-move", headers=headers)

    assert response.status_code == 200
    assert response.json()["source"] == "rules"
    assert response.json()["advice"].startswith("The deadline is in 2 days.")


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModel:
    def __init__(self, outcome):
        self.outcome = outcome
        self.messages = None

    def invoke(self, messages):
        self.messages = messages
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return FakeResponse(self.outcome)


def enable_provider(monkeypatch, model):
    monkeypatch.setattr(
        advice_service, "settings", replace(settings, anthropic_api_key="test-key", anthropic_model="test-model")
    )
    monkeypatch.setattr(advice_service, "create_chat_model", lambda: model)


def test_next_move_sends_only_status_and_deadline_metadata(client, register_and_login, monkeypatch):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(
        client, headers, company="Quillstone Software", position="QA Engineering Intern", notes="Secret note 123"
    )
    model = FakeModel("  Follow up politely.\n\nPrepare two project examples.  ")
    enable_provider(monkeypatch, model)

    response = client.post(f"/api/applications/{created['id']}/next-move", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"advice": "Follow up politely. Prepare two project examples.", "source": "claude"}
    sent = " ".join(content for _, content in model.messages)
    assert "Current stage: Planned." in sent
    assert "Days until deadline: 10" in sent
    for private in ["Quillstone", "QA Engineering", "Secret note", "ava.demo", "example.com", "test-key"]:
        assert private not in sent
    assert f"/{created['id']}" not in sent


@pytest.mark.parametrize("outcome", [TimeoutError("provider timeout"), RuntimeError("provider down"), "   "])
def test_next_move_falls_back_to_rules_on_provider_problems(client, register_and_login, monkeypatch, outcome):
    headers = register_and_login("ava.demo@example.com")
    created = create_application(client, headers)
    enable_provider(monkeypatch, FakeModel(outcome))

    response = client.post(f"/api/applications/{created['id']}/next-move", headers=headers)

    assert response.status_code == 200
    assert response.json()["source"] == "rules"
    assert response.json()["advice"] == advice_service.rule_based_advice("Planned", 10)


def test_next_move_falls_back_when_package_is_missing(monkeypatch):
    def missing_package():
        raise ImportError("langchain_anthropic is not installed")

    monkeypatch.setattr(
        advice_service, "settings", replace(settings, anthropic_api_key="test-key", anthropic_model="test-model")
    )
    monkeypatch.setattr(advice_service, "create_chat_model", missing_package)

    advice = advice_service.next_move("Interview", date(2027, 1, 10), today=date(2027, 1, 1))

    assert advice.source == "rules"
    assert advice.text.startswith("The deadline is in 9 days.")


def test_checklist_items_can_be_added_toggled_renamed_and_removed(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    application = create_application(client, headers)
    base = f"/api/applications/{application['id']}/checklist"

    cv = client.post(base, json={"label": "  CV  "}, headers=headers)
    letter = client.post(base, json={"label": "Cover letter"}, headers=headers)
    toggled = client.patch(f"{base}/{cv.json()['id']}", json={"done": True}, headers=headers)
    renamed = client.patch(f"{base}/{letter.json()['id']}", json={"label": "Motivation letter"}, headers=headers)
    removed = client.delete(f"{base}/{cv.json()['id']}", headers=headers)
    listed = client.get(base, headers=headers)

    assert cv.status_code == 201
    assert cv.json()["label"] == "CV"
    assert cv.json()["done"] is False
    assert toggled.json()["done"] is True
    assert renamed.json()["label"] == "Motivation letter"
    assert removed.status_code == 204
    assert [(item["label"], item["done"]) for item in listed.json()] == [("Motivation letter", False)]


@pytest.mark.parametrize(
    "payload",
    [{"label": ""}, {"label": "   "}, {"label": "x" * 81}, {"label": "CV", "done": True}, {}],
)
def test_checklist_rejects_invalid_new_items(client, register_and_login, payload):
    headers = register_and_login("ava.demo@example.com")
    application = create_application(client, headers)

    response = client.post(f"/api/applications/{application['id']}/checklist", json=payload, headers=headers)

    assert response.status_code == 422


def test_checklist_update_rejects_null_and_non_boolean_done(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    application = create_application(client, headers)
    base = f"/api/applications/{application['id']}/checklist"
    item = client.post(base, json={"label": "CV"}, headers=headers).json()

    for payload in ({"done": None}, {"label": None}, {"done": "yes"}, {"done": 1}):
        response = client.patch(f"{base}/{item['id']}", json=payload, headers=headers)
        assert response.status_code == 422, payload


def test_checklist_rejects_duplicates_and_caps_items(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    application = create_application(client, headers)
    base = f"/api/applications/{application['id']}/checklist"
    first = client.post(base, json={"label": "CV"}, headers=headers).json()
    second = client.post(base, json={"label": "Transcript"}, headers=headers).json()

    duplicate = client.post(base, json={"label": "cv"}, headers=headers)
    renamed_to_duplicate = client.patch(f"{base}/{second['id']}", json={"label": "CV "}, headers=headers)
    same_name = client.patch(f"{base}/{first['id']}", json={"label": "Cv"}, headers=headers)
    for index in range(18):
        assert client.post(base, json={"label": f"Task {index}"}, headers=headers).status_code == 201
    over_limit = client.post(base, json={"label": "One more"}, headers=headers)

    assert duplicate.status_code == 409
    assert renamed_to_duplicate.status_code == 409
    assert same_name.status_code == 200
    assert over_limit.status_code == 409
    assert over_limit.json() == {"detail": "A checklist can hold up to 20 items."}
    assert len(client.get(base, headers=headers).json()) == 20


def test_checklist_is_private_to_the_owner(client, register_and_login):
    owner = register_and_login("ava.demo@example.com")
    intruder = register_and_login("ben.demo@example.com")
    application = create_application(client, owner)
    other_application = create_application(client, intruder)
    base = f"/api/applications/{application['id']}/checklist"
    item = client.post(base, json={"label": "CV"}, headers=owner).json()
    foreign_path = f"/api/applications/{other_application['id']}/checklist/{item['id']}"

    attempts = [
        client.get(base, headers=intruder),
        client.post(base, json={"label": "Hijack"}, headers=intruder),
        client.patch(f"{base}/{item['id']}", json={"done": True}, headers=intruder),
        client.delete(f"{base}/{item['id']}", headers=intruder),
        client.patch(foreign_path, json={"done": True}, headers=intruder),
        client.delete(foreign_path, headers=intruder),
    ]

    assert [response.status_code for response in attempts] == [404] * 6
    assert client.get(base).status_code == 401
    assert client.get(base, headers=owner).json() == [item]
    missing = client.patch(f"{base}/999999", json={"done": True}, headers=owner)
    assert missing.json() == {"detail": "Checklist item not found."}


def interview_payload(**overrides):
    payload = {
        "scheduled_at": (datetime.now(UTC) + timedelta(days=3)).replace(microsecond=0).isoformat(),
        "kind": "Technical",
        "interviewer": "Dana from the data team",
        "location": "https://meet.example.com/abc",
        "notes": "Revise SQL joins.",
    }
    payload.update(overrides)
    return payload


def test_interviews_require_an_applied_application(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    application = create_application(client, headers)
    base = f"/api/applications/{application['id']}/interviews"

    too_early = client.post(base, json=interview_payload(), headers=headers)
    move_through(client, headers, application["id"], ["Applied"])
    scheduled = client.post(base, json=interview_payload(), headers=headers)

    assert too_early.status_code == 409
    assert "Applied" in too_early.json()["detail"]
    assert scheduled.status_code == 201
    body = scheduled.json()
    assert body["kind"] == "Technical"
    assert body["scheduled_at"].endswith("Z")
    assert body["application_id"] == application["id"]


def test_interviews_can_be_listed_updated_and_deleted(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    application = create_application(client, headers)
    move_through(client, headers, application["id"], ["Applied"])
    base = f"/api/applications/{application['id']}/interviews"
    later = client.post(base, json=interview_payload(scheduled_at="2027-03-02T10:00:00+05:00"), headers=headers).json()
    sooner = client.post(base, json=interview_payload(scheduled_at="2027-03-01T10:00:00Z", kind="HR"), headers=headers).json()

    listed = client.get(base, headers=headers).json()
    updated = client.patch(f"{base}/{later['id']}", json={"kind": "Final", "notes": ""}, headers=headers)
    deleted = client.delete(f"{base}/{sooner['id']}", headers=headers)
    remaining = client.get(base, headers=headers).json()

    assert [item["id"] for item in listed] == [sooner["id"], later["id"]]
    assert listed[1]["scheduled_at"] == "2027-03-02T05:00:00Z"
    assert updated.status_code == 200
    assert (updated.json()["kind"], updated.json()["notes"], updated.json()["interviewer"]) == (
        "Final", "", "Dana from the data team",
    )
    assert deleted.status_code == 204
    assert [item["id"] for item in remaining] == [later["id"]]


@pytest.mark.parametrize(
    "overrides",
    [
        {"scheduled_at": "2027-03-01T10:00:00"},
        {"scheduled_at": "next tuesday"},
        {"kind": "Coffee chat"},
        {"interviewer": "x" * 121},
        {"location": "x" * 201},
        {"notes": "x" * 1001},
        {"room": "B12"},
    ],
)
def test_interview_validation(client, register_and_login, overrides):
    headers = register_and_login("ava.demo@example.com")
    application = create_application(client, headers)
    move_through(client, headers, application["id"], ["Applied"])

    response = client.post(
        f"/api/applications/{application['id']}/interviews", json=interview_payload(**overrides), headers=headers
    )

    assert response.status_code == 422


def test_interviews_are_private_to_the_owner(client, register_and_login):
    owner = register_and_login("ava.demo@example.com")
    intruder = register_and_login("ben.demo@example.com")
    application = create_application(client, owner)
    move_through(client, owner, application["id"], ["Applied"])
    base = f"/api/applications/{application['id']}/interviews"
    interview = client.post(base, json=interview_payload(), headers=owner).json()

    attempts = [
        client.get(base, headers=intruder),
        client.post(base, json=interview_payload(), headers=intruder),
        client.patch(f"{base}/{interview['id']}", json={"kind": "HR"}, headers=intruder),
        client.delete(f"{base}/{interview['id']}", headers=intruder),
    ]

    assert [response.status_code for response in attempts] == [404] * 4
    assert client.get("/api/interviews/upcoming", headers=intruder).json() == []
    assert client.get("/api/interviews/upcoming").status_code == 401
    assert client.get(base, headers=owner).json() == [interview]
    missing = client.delete(f"{base}/999999", headers=owner)
    assert missing.json() == {"detail": "Interview not found."}


def test_upcoming_interviews_skip_past_ones_and_respect_limit(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    first = create_application(client, headers, company="Tidewater Freight")
    second = create_application(client, headers, company="Ridgeway Data")
    for application in (first, second):
        move_through(client, headers, application["id"], ["Applied"])
    now = datetime.now(UTC).replace(microsecond=0)
    for application, days in ((first, -2), (first, 5), (second, 1), (second, 9)):
        client.post(
            f"/api/applications/{application['id']}/interviews",
            json=interview_payload(scheduled_at=(now + timedelta(days=days)).isoformat()),
            headers=headers,
        )

    upcoming = client.get("/api/interviews/upcoming", headers=headers)
    limited = client.get("/api/interviews/upcoming", params={"limit": 2}, headers=headers)
    invalid = client.get("/api/interviews/upcoming", params={"limit": 0}, headers=headers)

    assert [item["company"] for item in upcoming.json()] == ["Ridgeway Data", "Tidewater Freight", "Ridgeway Data"]
    assert upcoming.json()[0]["status"] == "Applied"
    assert len(limited.json()) == 2
    assert invalid.status_code == 422


def test_profile_starts_empty_and_can_be_updated(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")

    empty = client.get("/api/me", headers=headers)
    updated = client.patch(
        "/api/me",
        json={
            "full_name": "  Ava Demo ",
            "university": "Demo University of Technology",
            "major": "Computer Science",
            "graduation_year": 2027,
            "target_role": "Data or backend internship",
        },
        headers=headers,
    )
    partial = client.patch("/api/me", json={"major": "", "graduation_year": None}, headers=headers)

    assert empty.status_code == 200
    assert empty.json()["email"] == "ava.demo@example.com"
    assert empty.json()["full_name"] == "" and empty.json()["graduation_year"] is None
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Ava Demo"
    assert partial.json()["major"] == ""
    assert partial.json()["graduation_year"] is None
    assert partial.json()["university"] == "Demo University of Technology"
    assert client.get("/api/me").status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"graduation_year": 1989},
        {"graduation_year": 2101},
        {"graduation_year": "2027"},
        {"full_name": "x" * 121},
        {"full_name": None},
        {"email": "new@example.com"},
        {"password_hash": "x"},
    ],
)
def test_profile_rejects_invalid_fields(client, register_and_login, payload):
    headers = register_and_login("ava.demo@example.com")

    response = client.patch("/api/me", json=payload, headers=headers)

    assert response.status_code == 422


def test_profile_changes_only_the_signed_in_user(client, register_and_login):
    ava = register_and_login("ava.demo@example.com")
    ben = register_and_login("ben.demo@example.com")

    client.patch("/api/me", json={"full_name": "Ben Demo"}, headers=ben)

    assert client.get("/api/me", headers=ava).json()["full_name"] == ""
    assert client.get("/api/me", headers=ben).json()["full_name"] == "Ben Demo"


def test_password_change_requires_current_password(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    new_password = "brand-new-horse-77"

    wrong = client.post("/api/me/password", json={"current_password": "wrong-one", "new_password": new_password}, headers=headers)
    same = client.post("/api/me/password", json={"current_password": PASSWORD, "new_password": PASSWORD}, headers=headers)
    short = client.post("/api/me/password", json={"current_password": PASSWORD, "new_password": "short"}, headers=headers)
    changed = client.post("/api/me/password", json={"current_password": PASSWORD, "new_password": new_password}, headers=headers)
    old_login = client.post("/api/auth/login", json={"email": "ava.demo@example.com", "password": PASSWORD})
    new_login = client.post("/api/auth/login", json={"email": "ava.demo@example.com", "password": new_password})

    assert wrong.status_code == 400
    assert wrong.json() == {"detail": "Current password is incorrect."}
    assert same.status_code == 400
    assert short.status_code == 422
    assert changed.status_code == 204
    assert old_login.status_code == 401
    assert new_login.status_code == 200


@pytest.fixture
def logo_source(monkeypatch):
    calls = []
    logos = {"stripe.com": logo_service.Logo(content=b"\x89PNG-stripe", media_type="image/png")}

    def fake_download(host):
        calls.append(host)
        return logos.get(host)

    monkeypatch.setattr(logo_service, "download_logo", fake_download)
    return calls


def test_logo_is_served_with_browser_cache(client, logo_source):
    response = client.get("/api/logos/stripe.com")

    assert response.status_code == 200
    assert response.content == b"\x89PNG-stripe"
    assert response.headers["content-type"] == "image/png"
    assert "max-age" in response.headers["cache-control"]
    assert response.headers["content-security-policy"] == "default-src 'none'"


def test_missing_or_invalid_logo_host_returns_404(client, logo_source):
    unknown = client.get("/api/logos/bluepeak-labs.example")
    local = client.get("/api/logos/localhost")
    upper = client.get("/api/logos/Stripe.com")

    assert [unknown.status_code, local.status_code, upper.status_code] == [404, 404, 404]
    assert logo_source == ["bluepeak-labs.example"]


class FakeLogoResponse:
    def __init__(self, content, media_type):
        self.content = content
        self.headers = Message()
        self.headers["Content-Type"] = media_type

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, limit):
        return self.content[:limit]


@pytest.mark.parametrize(("content", "media_type", "expected"), [
    (b"icon", "image/x-icon", True),
    (b"<svg onload=alert(1)>", "image/svg+xml", False),
    (b"<html>", "text/html", False),
    (b"", "image/png", False),
    (b"x" * (logo_service.MAX_LOGO_BYTES + 1), "image/png", False),
])
def test_download_keeps_only_small_raster_images(monkeypatch, content, media_type, expected):
    requested = []

    def fake_urlopen(request, timeout):
        requested.append((request.full_url, timeout))
        return FakeLogoResponse(content, media_type)

    monkeypatch.setattr(logo_service.urllib.request, "urlopen", fake_urlopen)

    logo = logo_service.download_logo("stripe.com")

    assert (logo is not None) is expected
    assert requested == [("https://icons.duckduckgo.com/ip3/stripe.com.ico", logo_service.LOGO_TIMEOUT_SECONDS)]


def test_network_failure_means_no_logo(monkeypatch):
    def failing_download(host):
        raise TimeoutError

    monkeypatch.setattr(logo_service, "download_logo", failing_download)

    assert logo_service.find_logo("stripe.com") is None


def test_analytics_starts_empty(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")

    response = client.get("/api/analytics", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 0
    assert body["funnel"] == [
        {"stage": stage, "count": 0} for stage in ("Applied", "Interview", "Offer", "Accepted")
    ]
    weeks = [date.fromisoformat(item["week_start"]) for item in body["weekly"]]
    assert len(weeks) == 8
    assert all(week.weekday() == 0 for week in weeks)
    assert weeks[-1] <= datetime.now(UTC).date() < weeks[-1] + timedelta(days=7)
    assert [item["count"] for item in body["weekly"]] == [0] * 8


def test_analytics_counts_stages_reached_by_own_applications(client, register_and_login):
    headers = register_and_login("ava.demo@example.com")
    other = register_and_login("ben.demo@example.com")
    accepted = create_application(client, headers)
    rejected = create_application(client, headers)
    create_application(client, headers)
    move_through(client, headers, accepted["id"], ["Applied", "Interview", "Offer", "Accepted"])
    move_through(client, headers, rejected["id"], ["Applied", "Rejected"])
    foreign = create_application(client, other)
    move_through(client, other, foreign["id"], ["Applied", "Interview"])

    body = client.get("/api/analytics", headers=headers).json()

    assert body["total"] == 3
    assert [(item["stage"], item["count"]) for item in body["funnel"]] == [
        ("Applied", 2), ("Interview", 1), ("Offer", 1), ("Accepted", 1),
    ]
    assert body["weekly"][-1]["count"] == 2
    assert sum(item["count"] for item in body["weekly"]) == 2


def test_analytics_groups_applications_by_week(client, register_and_login, db_session):
    headers = register_and_login("ava.demo@example.com")
    sent = [create_application(client, headers) for _ in range(3)]
    for application in sent:
        move_through(client, headers, application["id"], ["Applied"])
    today = date(2026, 12, 17)
    moments = [datetime(2026, 12, 14, 9, tzinfo=UTC), datetime(2026, 12, 4, 9, tzinfo=UTC), datetime(2026, 9, 1, tzinfo=UTC)]
    for application, moment in zip(sent, moments, strict=True):
        db_session.execute(
            StatusHistory.__table__.update()
            .where(StatusHistory.application_id == application["id"], StatusHistory.to_status == "Applied")
            .values(changed_at=moment)
        )
    db_session.commit()
    user_id = db_session.scalar(select(User.id).where(User.email == "ava.demo@example.com"))

    weekly = analytics_service.build_analytics(db_session, user_id, today=today)["weekly"]

    assert weekly[0]["week_start"] == date(2026, 10, 26)
    assert weekly[-1]["week_start"] == date(2026, 12, 14)
    assert [item["count"] for item in weekly] == [0, 0, 0, 0, 0, 1, 0, 1]


def test_analytics_requires_login(client):
    assert client.get("/api/analytics").status_code == 401
