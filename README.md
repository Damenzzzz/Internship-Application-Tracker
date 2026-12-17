# Internship Application Tracker

A private tracker for internship applications. Each student keeps their own list of applications (company, position, deadline, notes), moves each one through a fixed seven-stage workflow, and sees a timeline of every status change. Nobody else can see or change their records.

CSS 225 Web Programming Fundamentals, final project, topic 11.

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS and vanilla JavaScript ES modules, Fetch API with `async`/`await` |
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| Database | PostgreSQL 17, SQLAlchemy 2.x, Alembic migrations |
| Security | Argon2id password hashing, JWT bearer tokens, owner checks on every query |
| Optional | Server-side "Next Move" advice through LangChain `ChatAnthropic`, with a rule-based fallback |

> **Repository status.** The project is built in three parts: database (`backend/database.py`, `backend/models.py`, `alembic/`, `scripts/seed_demo.py`, `docs/ERD.md`), backend API (`backend/` routers, schemas, services, security) and frontend (`frontend/`). The complete application, including the quick start and demo below, needs all three parts on `main`. Until a part is merged, the commands that depend on it (for example `alembic upgrade head` or opening the web page) will not work yet.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [API and the protected route contract](#api-and-the-protected-route-contract)
- [Status workflow](#status-workflow)
- [Data model](#data-model)
- [Ownership and transactions](#ownership-and-transactions)
- [Frontend states](#frontend-states)
- [Optional Next Move advice](#optional-next-move-advice)
- [Tests and reproducibility](#tests-and-reproducibility)
- [Run with Docker and deploy](#run-with-docker-and-deploy)
- [Demo walkthrough](#demo-walkthrough)
- [Project structure](#project-structure)
- [Team and contributions](#team-and-contributions)
- [AI use](#ai-use)
- [Security notes](#security-notes)
- [Known limitations](#known-limitations)
- [Submission note](#submission-note)
- [Dependency documentation](#dependency-documentation)

## Features

- Registration and login with email and password; passwords are stored only as Argon2id hashes.
- JWT bearer authentication on every application endpoint; logout in the frontend clears the token.
- A student profile (name, university, major, graduation year, what you are looking for) with initials in the header, and a password change that requires the current password.
- Private CRUD for applications: company, position, deadline and notes.
- Seven statuses with server-enforced transitions; every change, including creation, is written to `status_history`.
- Status filter executed in PostgreSQL (`GET /api/applications?status=Interview`).
- Search by company or position and sort by deadline, priority, last update or company name, also in PostgreSQL.
- A Dream, Target or Backup priority on every application.
- An optional company website. The file then shows the company logo; without a logo it shows the first letter of the company.
- Interviews per application (date and time, type, interviewer, place or link, preparation notes) and the next three upcoming interviews on the dashboard. Interviews can be added only after the application is `Applied`.
- A documents checklist per application (CV, cover letter, transcript or any custom task) with progress, quick-add suggestions and up to 20 items.
- Dashboard: count per status, applications due in the next 14 days, overdue planned applications.
- Insights on the dashboard: how many applications reached Applied, Interview, Offer and Accepted (with the share of applied), and how many were sent per week over the last 8 weeks. Both come from `status_history`.
- Details panel with only the allowed next actions and a timeline of status changes.
- Visible loading, success, empty and error states.
- Demo seed with two accounts (11 and 3 applications) for the defence.
- Optional Next Move suggestion; the application works fully without it.

## Architecture

FastAPI serves both the API and the static frontend from one origin, so the browser needs no CORS setup and no hardcoded host.

```mermaid
flowchart LR
    browser["Browser<br/>frontend/index.html + js modules"]
    subgraph api["FastAPI app (backend.main:app)"]
        routers["routers<br/>HTTP endpoints"]
        security["security.py<br/>JWT + Argon2id"]
        schemas["schemas<br/>Pydantic v2"]
        services["services<br/>business rules"]
        models["models.py<br/>SQLAlchemy ORM"]
    end
    db[("PostgreSQL 17<br/>users, applications, status_history")]
    llm["Anthropic API<br/>optional"]

    browser -- "fetch /api/... with Bearer token" --> routers
    routers --> security
    routers --> schemas
    routers --> services
    services --> models
    models --> db
    services -. "stage + days to deadline only" .-> llm
```

- `GET /` returns `frontend/index.html`; the `frontend/` folder is mounted at `/static`.
- Routers translate HTTP to service calls. Services hold the rules (ownership, transitions, history). Models describe tables; Alembic migrations create them.
- One database session per request comes from `get_db()` in `backend/database.py`; services commit or roll back.

### One request end to end: changing a status

```mermaid
sequenceDiagram
    autonumber
    actor U as Student
    participant B as Browser (frontend/js)
    participant A as FastAPI router
    participant S as security.get_current_user
    participant V as services.applications
    participant P as PostgreSQL

    U->>B: Click "Move to interview"
    B->>A: PATCH /api/applications/12/status<br/>Authorization: Bearer token<br/>body status = Interview
    A->>S: Verify token signature and expiry
    alt token missing, invalid or expired
        S-->>B: 401 Could not validate credentials
        B-->>U: Session ended, show sign-in
    else token valid
        S->>P: SELECT user by id from token
        P-->>S: User row
        A->>A: Pydantic validates body (unknown status gives 422)
        A->>V: change_status(user_id, 12, Interview)
        V->>P: BEGIN, SELECT application WHERE id = 12 AND user_id = me FOR UPDATE
        alt no row (missing or owned by someone else)
            V-->>B: 404 Application not found
        else transition not allowed from current status
            V->>P: ROLLBACK
            V-->>B: 409 Status cannot change from X to Interview
        else allowed
            V->>P: UPDATE applications SET status = Interview
            V->>P: INSERT status_history (Applied to Interview)
            V->>P: COMMIT
            V-->>A: Updated application
            A-->>B: 200 application JSON
            B->>A: GET /api/applications/12/history
            A-->>B: 200 timeline, oldest first
            B-->>U: New status stamp, timeline and a success toast
        end
    end
```

## Quick start

These steps start the full application on your own computer. Run every command from the repository root.

### 1. Prerequisites

- Python **3.12** (`python3.12 --version`)
- PostgreSQL **17** running locally (Postgres.app, Homebrew, the official installer or Docker)
- Git

### 2. Get the code and create a virtual environment

```bash
git clone https://github.com/Damenzzzz/Internship-Application-Tracker.git
cd Internship-Application-Tracker
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Create two databases

The application uses a development database; the tests use a **separate** database that they wipe. Never point both at the same database.

With a local PostgreSQL 17 superuser (often `postgres`):

```bash
psql -U postgres -c "CREATE ROLE tracker LOGIN PASSWORD 'choose_a_local_password'"
createdb -U postgres -O tracker internship_tracker
createdb -U postgres -O tracker internship_tracker_test
```

Or with Docker:

```bash
docker run --name iat-postgres -e POSTGRES_USER=tracker -e POSTGRES_PASSWORD=choose_a_local_password \
  -e POSTGRES_DB=internship_tracker -p 5432:5432 -d postgres:17
docker exec iat-postgres createdb -U tracker internship_tracker_test
```

`choose_a_local_password` is a placeholder: pick your own local-only value.

### 4. Create `.env`

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

The second command prints a random secret made from 32 random bytes. Open `.env` and fill it in:

```dotenv
DATABASE_URL=postgresql+psycopg://tracker:<your_db_password>@localhost:5432/internship_tracker
TEST_DATABASE_URL=postgresql+psycopg://tracker:<your_db_password>@localhost:5432/internship_tracker_test
JWT_SECRET=<paste the generated value>
JWT_EXPIRE_MINUTES=60
DEMO_PASSWORD=<a demo-only password, at least 8 characters>
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-haiku-5-5
```

`.env` is listed in `.gitignore`; never commit it. The backend refuses to start if `JWT_SECRET` is shorter than 32 characters.

### 5. Migrate and check the schema

```bash
alembic upgrade head
alembic check
```

`alembic check` should report that no new upgrade operations were detected, which means the models and the migrations agree.

### 6. Load the demo data (optional but recommended)

```bash
python -m scripts.seed_demo            # creates the two demo accounts once
python -m scripts.seed_demo --reset    # recreates only the demo accounts
```

Both accounts use the `DEMO_PASSWORD` from `.env`. See [Demo walkthrough](#demo-walkthrough).

### 7. Run the server

```bash
uvicorn backend.main:app --reload
```

Open <http://127.0.0.1:8000> for the application and <http://127.0.0.1:8000/docs> for the interactive API documentation. Drop `--reload` when you are not editing code.

### 8. Run the tests

```bash
python -m pytest -q
```

Details in [Tests and reproducibility](#tests-and-reproducibility).

## Configuration

All configuration comes from environment variables, loaded from `.env` by `python-dotenv`. `.env.example` lists them with placeholders only.

| Variable | Required | Used by | Meaning |
|---|---|---|---|
| `DATABASE_URL` | yes | backend, Alembic, seed | Development database, `postgresql+psycopg://USER:PASSWORD@HOST:5432/internship_tracker` |
| `TEST_DATABASE_URL` | for tests | tests | Separate test database, wiped by the tests; its name ends in `_test` |
| `JWT_SECRET` | yes | backend | Random signing key, at least 32 characters |
| `JWT_EXPIRE_MINUTES` | no, default 60 | backend | Token lifetime, 1 to 1440 minutes |
| `DEMO_PASSWORD` | for the seed | `scripts/seed_demo.py` | Password of both demo accounts, at least 8 characters |
| `ANTHROPIC_API_KEY` | no | Next Move | Empty disables the AI provider; rule-based advice is used |
| `ANTHROPIC_MODEL` | no | Next Move | Model name for `ChatAnthropic`; empty disables the AI provider |

## API and the protected route contract

All bodies are JSON. `204` responses have no body. Errors follow the FastAPI shape: `{"detail": "message"}`, or for `422` a list of `{"loc", "msg", "type"}` items.

| Method and path | Auth | Body | Success | Errors |
|---|---|---|---|---|
| `POST /api/auth/register` | no | `email`, `password` | `201` `{id, email}` | `409` email taken, `422` |
| `POST /api/auth/login` | no | `email`, `password` | `200` `{access_token, token_type: "bearer"}` | `401`, `422` |
| `GET /api/me` | yes | | `200` profile of the signed-in user | `401` |
| `PATCH /api/me` | yes | any of `full_name`, `university`, `major`, `target_role` (up to 120 characters each, empty string clears), `graduation_year` (1990 to 2100 or `null`) | `200` profile | `401`, `422` |
| `POST /api/me/password` | yes | `current_password`, `new_password` (8 to 128) | `204` | `400` wrong current password or same password, `401`, `422` |
| `GET /api/applications` | yes | optional `?status=`, `?q=` (up to 120 characters, matches company or position), `?sort=deadline\|priority\|updated\|company` | `200` list, ordered by deadline unless `sort` is given | `401`, `422` unknown status or sort |
| `POST /api/applications` | yes | `company`, `position`, `deadline`, `notes`, `priority` (default `Target`), `website` (default empty) | `201` application, status `Planned` | `401`, `422` |
| `GET /api/applications/{id}` | yes | | `200` application | `401`, `404` |
| `PATCH /api/applications/{id}` | yes | any of `company`, `position`, `deadline`, `notes`, `priority`, `website` (empty string clears) | `200` application | `401`, `404`, `422` |
| `DELETE /api/applications/{id}` | yes | | `204` | `401`, `404` |
| `PATCH /api/applications/{id}/status` | yes | `status` | `200` application | `401`, `404`, `409`, `422` |
| `GET /api/applications/{id}/history` | yes | | `200` list, oldest first | `401`, `404` |
| `POST /api/applications/{id}/next-move` | yes | | `200` `{advice, source}` | `401`, `404` |
| `GET /api/applications/{id}/interviews` | yes | | `200` list, earliest first | `401`, `404` |
| `POST /api/applications/{id}/interviews` | yes | `scheduled_at` (ISO date-time with a time zone), `kind` (`Phone screen`, `Technical`, `HR`, `Onsite`, `Final`), optional `interviewer` (120), `location` (200), `notes` (1000) | `201` interview | `401`, `404`, `409` while the application is `Planned`, `422` |
| `PATCH /api/applications/{id}/interviews/{interview_id}` | yes | any of the fields above | `200` interview | `401`, `404`, `422` |
| `DELETE /api/applications/{id}/interviews/{interview_id}` | yes | | `204` | `401`, `404` |
| `GET /api/interviews/upcoming` | yes | optional `?limit=` 1 to 20, default 5 | `200` future interviews of the current user with company and position, earliest first | `401`, `422` |
| `GET /api/applications/{id}/checklist` | yes | | `200` list, oldest first | `401`, `404` |
| `POST /api/applications/{id}/checklist` | yes | `label` (1 to 80 characters) | `201` item, `done` false | `401`, `404`, `409` duplicate label or more than 20 items, `422` |
| `PATCH /api/applications/{id}/checklist/{item_id}` | yes | any of `label`, `done` (true or false) | `200` item | `401`, `404`, `409` duplicate label, `422` |
| `DELETE /api/applications/{id}/checklist/{item_id}` | yes | | `204` | `401`, `404` |
| `GET /api/analytics` | yes | | `200` `{total, funnel, weekly}`: applications that reached each stage and applications sent per week (8 weeks, Monday start, UTC) | `401` |
| `GET /api/logos/{host}` | no | | `200` image, cached by the browser for 7 days | `404` no logo or not a valid host |

Field rules: email is valid, at most 254 characters, stored trimmed and lowercased; password 8 to 128 characters; company and position 1 to 120 characters after trimming; deadline is an ISO date `YYYY-MM-DD`; notes at most 2000 characters, default empty; website is stored as a lowercase host without `https://`, `www.` or a path, so `https://www.Stripe.com/jobs` becomes `stripe.com`. Request bodies reject unknown fields, so sending `status` to the edit endpoint or a `user_id` anywhere returns `422`.

### Protected route rules

1. Every `/api/applications...` route depends on `get_current_user` in `backend/security.py`.
2. The client sends `Authorization: Bearer <access_token>`. The token is an HS256 JWT with `sub` (user id), `iat` and `exp`. A missing, malformed, wrongly signed or expired token, or a token for a deleted user, returns **401** with `WWW-Authenticate: Bearer`.
3. The user id comes **only** from the verified token. The API never accepts an owner id from the request.
4. Every query filters by `user_id = current user`. A record that does not exist and a record that belongs to someone else both return **404 "Application not found."**, so the API does not reveal which ids exist.
5. Login answers wrong email and wrong password with the same **401**; for an unknown email it still runs one Argon2 verification, so the response time does not reveal whether the account exists.
6. Logout happens in the frontend: it deletes the token from `sessionStorage` and clears every in-memory list. There is no server-side token list; a token stays valid until `exp` (see [Known limitations](#known-limitations)).

## Status workflow

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Planned : create
    Planned --> Applied : Mark as applied
    Applied --> Interview : Move to interview
    Applied --> Rejected : Mark as rejected
    Interview --> Offer : Record an offer
    Interview --> Rejected : Mark as rejected
    Offer --> Accepted : Accept offer
    Offer --> Declined : Decline offer
    Accepted --> [*]
    Declined --> [*]
    Rejected --> [*]
```

| Status | Meaning | Kind | Allowed next statuses |
|---|---|---|---|
| Planned | Preparing to apply | open | Applied |
| Applied | Application sent, waiting for a reply | open | Interview, Rejected |
| Interview | In the interview process | open | Offer, Rejected |
| Offer | Offer received, decision pending | open | Accepted, Declined |
| Accepted | Offer accepted | final | none |
| Declined | Offer declined | final | none |
| Rejected | Not selected (after Applied or after Interview) | final | none |

Rules and terms:

- **Status** is the stored stage of one application, one of the seven values above. Every new application starts as `Planned`; the create and edit forms cannot set it.
- A status changes only through `PATCH /api/applications/{id}/status`. The allowed map is `ALLOWED_TRANSITIONS` in `backend/services/applications.py`; the frontend copy in `frontend/js/status.js` only decides which buttons to show.
- Skipping a stage (Planned to Interview), going back (Interview to Applied), the same status again, or any change from a final status returns **409**. A value outside the seven returns **422**.
- Company, position, deadline and notes stay editable in every status; delete is allowed in every status and also removes the history.
- **Due soon** and **overdue** are labels computed from the deadline in the browser, not statuses. The dashboard counts open `Planned` and `Applied` records due within 14 days, and `Planned` records whose deadline has passed.
- **UI state** (loading, success, empty, error) is a separate idea: it describes what the page is doing, not the application. See [Frontend states](#frontend-states).

## Data model

Five tables. Full column and constraint reference: [`docs/ERD.md`](docs/ERD.md).

```mermaid
erDiagram
    USERS ||--o{ APPLICATIONS : owns
    APPLICATIONS ||--|{ STATUS_HISTORY : records
    APPLICATIONS ||--o{ CHECKLIST_ITEMS : needs
    APPLICATIONS ||--o{ INTERVIEWS : schedules

    USERS {
        int id PK
        varchar email UK "254, stored lowercased and trimmed"
        varchar password_hash "Argon2id PHC string"
        timestamptz created_at
        varchar full_name "max 120, default empty"
        varchar university "max 120, default empty"
        varchar major "max 120, default empty"
        smallint graduation_year "NULL or 1990 to 2100"
        varchar target_role "max 120, default empty"
    }
    APPLICATIONS {
        int id PK
        int user_id FK "users.id, ON DELETE CASCADE"
        varchar company "1 to 120, not blank"
        varchar position "1 to 120, not blank"
        date deadline
        text notes "max 2000, default empty"
        varchar status "CHECK one of seven, default Planned"
        varchar priority "CHECK Dream, Target or Backup, default Target"
        varchar website "empty or a lowercase host"
        timestamptz created_at
        timestamptz updated_at
    }
    STATUS_HISTORY {
        int id PK
        int application_id FK "applications.id, ON DELETE CASCADE"
        varchar from_status "NULL only for the creation entry"
        varchar to_status "CHECK one of seven"
        timestamptz changed_at
    }
    INTERVIEWS {
        int id PK
        int application_id FK "applications.id, ON DELETE CASCADE"
        timestamptz scheduled_at
        varchar kind "CHECK one of five interview types"
        varchar interviewer "max 120, default empty"
        varchar location "max 200, default empty"
        text notes "max 1000, default empty"
        timestamptz created_at
    }
    CHECKLIST_ITEMS {
        int id PK
        int application_id FK "applications.id, ON DELETE CASCADE"
        varchar label "1 to 80, not blank, unique per application ignoring case"
        boolean done "default false"
        timestamptz created_at
    }
```

- One user owns zero or more applications; one application has one or more history rows (the first is `NULL → Planned`).
- `status` is a `VARCHAR(20)` with a `CHECK` constraint rather than a PostgreSQL `ENUM`: equally strict, and easier to change in a migration.
- `status_history` also checks `from_status IS NULL OR from_status <> to_status`.
- Indexes: `(user_id, status)` for the filter, `(user_id, deadline)` for the ordered list, `(application_id, changed_at)` for the timeline.
- Constraint names follow a fixed naming convention, so migrations are stable. The schema is created only by Alembic migrations in `alembic/versions/`, never by `create_all()`.

## Ownership and transactions

| Concern | Database | Backend service |
|---|---|---|
| Valid status values | `CHECK` constraints | Pydantic `Literal`, `422` |
| Allowed transitions | not encoded in SQL | `ALLOWED_TRANSITIONS`, `409` |
| Owner-only access | foreign keys, `(user_id, ...)` indexes | every query filters by the current user, `404` otherwise |
| Unique email | `uq_users_email` | catches `IntegrityError`, `409` |
| Status change consistency | one transaction | row lock, update, history insert, one commit |

Why it is built this way:

- **Create** inserts the application and its first history row (`NULL → Planned`) and commits once, so an application never exists without history.
- **Status change** (`change_status`) selects the row `WHERE id = :id AND user_id = :me ... FOR UPDATE`, checks the transition against the status it just locked, updates the status, inserts one history row and commits. If anything fails, nothing is written. Two simultaneous requests for the same application are serialised by the row lock: the second waits, then checks against the already-changed status and gets `409` if its move is no longer allowed. So the history cannot contain two branches from the same status.
- **Edit and delete** also lock the owner's row before writing. Delete cascades to the history in PostgreSQL (`ON DELETE CASCADE`).
- The ownership filter sits in the same `SELECT` that loads the record, so there is no window between "check owner" and "use record".

## Frontend states

The single page `frontend/index.html` has an auth view and an app view. All text from the API is inserted with `textContent`, never `innerHTML`. The only value kept in browser storage is the token (`sessionStorage`, key `iat.token`); lists, details and history always come from the API.

| State | Where it appears | What the user sees |
|---|---|---|
| Loading | list, details, history, Next Move, every submit | "Loading applications…" or skeleton rows, `aria-busy="true"`, submit button shows "Saving…" and is disabled |
| Success | create, edit, status change, delete, register | short toast in a `role="status"` live region |
| Empty | no applications | illustration, "No applications yet", "Add your first application" |
| Empty, filtered | filter with no matches | "No applications with status Interview." and "Show all" |
| Error, validation | `422` | message under the field named by `loc` |
| Error, request | network failure or `5xx` | banner with `role="alert"` and "Try again" |
| Error, specific | `401`, `404`, `409` | session ended and sign-in; "This application was not found."; the server's transition message, then details reload |

## Optional Next Move advice

`POST /api/applications/{id}/next-move` returns two or three sentences of practical advice for one application and a `source` field.

- **What is sent to the provider:** only the current stage, the number of days until the deadline (negative when it has passed) and the list of possible next stages derived from the stage. Company, position, notes, email, ids and other user data are never sent. The browser sends no body.
- **Where it runs:** on the server, through LangChain `ChatAnthropic` (`backend/services/advice.py`). The API key never reaches the browser.
- **Enable it:** `python -m pip install -r requirements-ai.txt`, then set `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` in `.env`. Without the package, the key or the model, or on any provider error or timeout (8 seconds, no retries), the endpoint returns deterministic rule-based advice with `source: "rules"`. With the provider it returns `source: "claude"`; the frontend shows a small "Claude" or "Rule-based" badge.
- The course does not require external or paid AI services. Nothing else in the application depends on this endpoint, and the demo works with `ANTHROPIC_API_KEY` left empty.
- This runtime feature is separate from the AI assistance used while developing the project, which is described in [AI_USE.md](AI_USE.md).

## Tests and reproducibility

Tests run only against `TEST_DATABASE_URL`, never the development database. The database tests skip when it is not set and refuse to run when it equals `DATABASE_URL`.

```bash
source .venv/bin/activate
alembic upgrade head                      # development database
alembic check                             # models and migrations agree
python -m pytest -q                       # all tests on the test database
python -m pytest tests/test_database.py -q  # database tests only
```

The current version passed 166 automated tests on PostgreSQL 17 (148 API and 18 database tests). The reference demo preserved an application and its history through a local server restart. In that demo, Next Move returned `source: "claude"` with fictional data and `source: "rules"` with the provider disabled.

Run the suite with `python -m pytest` so the repository root is on the import path.

How the course minimum maps to the tests:

| Course requirement | Required check |
|---|---|
| Successful registration | `POST /api/auth/register` returns `201` and the email is stored lowercased |
| Successful login | login returns a bearer token that opens a protected route |
| Protected request rejected | no token, a malformed token and an expired token all get `401` |
| Main resource created | `POST /api/applications` returns `201`, status `Planned` and one history row |
| Another user's modification rejected | user B gets `404` on user A's record for read, edit, status change and delete, and A's record is unchanged |
| Invalid input or rule violation rejected | invalid fields give `422`; a skipped or backward transition gives `409` and adds no history row |

API tests sit in `tests/` next to `tests/conftest.py`; keep this table in sync with their names. The database tests (`tests/test_database.py`) also cover migrations up, down and up again, models matching migrations, constraints, cascade delete, rollback leaving no partial rows, and the seed data.

Reproducibility:

- Exact package versions are pinned in `requirements.txt`; the optional AI package is pinned in `requirements-ai.txt`.
- The schema comes only from Alembic migrations, checked by `alembic check`.
- The seed is deterministic and relative to the day it runs, so the demo always has current, overdue and past deadlines.
- Manual checks the course asks for: full browser CRUD, persistence after page reload **and** after restarting `uvicorn`, and the accepted and rejected paths of the workflow. Run them with the [Demo walkthrough](#demo-walkthrough).

## Run with Docker and deploy

`compose.yaml` runs three containers: PostgreSQL 17, the application and Caddy in front of it. On start the application applies migrations and creates the demo accounts if they do not exist yet. The database and the HTTPS certificates live in Docker volumes, so they survive restarts.

Create `.env` next to `compose.yaml` with real random values:

```bash
cat > .env <<ENV
POSTGRES_PASSWORD=$(python3 -c "import secrets; print(secrets.token_hex(24))")
JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
DEMO_PASSWORD=<a demo-only password, at least 8 characters>
SITE_ADDRESS=:80
ENV
docker compose up -d --build
```

With `SITE_ADDRESS=:80` the site opens at <http://localhost>. On a server with a public IP, set `SITE_ADDRESS` to a domain that points to it, for example `203.0.113.10.sslip.io`; Caddy then gets a free Let's Encrypt certificate and serves HTTPS on port 443. Several addresses can be listed with commas, for example `SITE_ADDRESS=tracker.example.com, 203.0.113.10.sslip.io`, so an old link keeps working. The server needs ports 80 and 443 open. `ANTHROPIC_API_KEY` in `.env` turns on Next Move; without it the rules give the advice.

To update a running server: `git pull && docker compose up -d --build`.

## Demo walkthrough

`python -m scripts.seed_demo` creates two accounts on the reserved `example.com` domain. All companies are invented. Both use `DEMO_PASSWORD`.

| Account | Applications | Purpose |
|---|---|---|
| `ava.demo@example.com` | 11, covering all seven statuses and every transition path, including an overdue `Planned` one | Main demo: dashboard, filters, timelines |
| `ben.demo@example.com` | 3: `Planned`, `Applied`, `Interview` | Second account for the privacy check |

### Valid path: CRUD, status and history

1. Open <http://127.0.0.1:8000> and sign in as `ava.demo@example.com`. The dashboard shows counts for all seven statuses.
2. Click the `Interview` filter. The list is filtered by the server; click `All` again.
3. Click **New application**. Enter company `Quietbrook Systems` (invented), position `Backend Developer Intern`, a deadline next month and a short note. Click **Add application**. The toast says "Application added." and the record opens with status `Planned` and the timeline entry "Created as Planned".
4. Click **Edit**, change the notes, save. "Changes saved."
5. Click **Mark as applied**, then **Move to interview**. The stamp changes and the timeline grows: `Planned → Applied`, `Applied → Interview`.
6. Reload the page, then stop and restart `uvicorn` and reload again. The record and its history are still there, because they live in PostgreSQL.
7. Click **Delete**, confirm. "Application deleted." The record and its history are gone.

### Added features

1. **Search, sort and priority.** Type `ledger` in the search box: only Orchard Ledger stays. Clear it, choose **Priority** in the sort menu: Dream files come first.
2. **Documents.** Open Kestrel Robotics. Under **Documents**, tick `Cover letter`, add `Portfolio` with a quick-add chip, then remove it. The progress line changes each time.
3. **Interviews.** Open Tidewater Freight. Its next interview is also in **Upcoming interviews** on the dashboard. Click **Schedule interview**, add one for tomorrow and see it appear in both places.
4. **Company logo.** Open any file, click **Edit** and enter `https://www.github.com/careers` as the website. After saving, the website shows as `github.com` and the logo appears on the folder tab and next to the company name. A made-up domain keeps the first letter instead.
5. **Insights.** Mark a `Planned` file as applied. In **Insights** the Applied count and this week's bar grow by one.
6. **Profile.** Click your name in the header, change the university, save. The header shows the new initials and name. The same dialog changes the password; a wrong current password is rejected.

### Invalid action: a forbidden transition

The interface shows only allowed buttons, so test the rule directly against the API. In <http://127.0.0.1:8000/docs>, click **Authorize** and paste Ava's token, or use `curl`:

```bash
set -a; source .env; set +a
BASE=http://127.0.0.1:8000/api
login() {
  curl -s -X POST "$BASE/auth/login" -H "Content-Type: application/json" \
    -d "{\"email\":\"$1\",\"password\":\"$DEMO_PASSWORD\"}" |
    python -c "import json, sys; print(json.load(sys.stdin)['access_token'])"
}
AVA=$(login ava.demo@example.com)
curl -s "$BASE/applications?status=Planned" -H "Authorization: Bearer $AVA"
```

Take an `id` from the output and try to skip two stages:

```bash
curl -s -i -X PATCH "$BASE/applications/<id>/status" \
  -H "Authorization: Bearer $AVA" -H "Content-Type: application/json" \
  -d '{"status":"Offer"}'
```

Expected: `409` with `{"detail":"Status cannot change from Planned to Offer."}`, and `GET .../history` shows no new row. Sending `{"status":"Pending"}` gives `422`; any change of an `Accepted`, `Declined` or `Rejected` record gives `409`.

### Privacy: two accounts

1. In the same shell, sign in as Ben and ask for one of Ava's ids:

   ```bash
   BEN=$(login ben.demo@example.com)
   curl -s -i "$BASE/applications/<ava_id>" -H "Authorization: Bearer $BEN"
   curl -s -i -X PATCH "$BASE/applications/<ava_id>" -H "Authorization: Bearer $BEN" \
     -H "Content-Type: application/json" -d '{"notes":"changed by Ben"}'
   curl -s -i -X DELETE "$BASE/applications/<ava_id>" -H "Authorization: Bearer $BEN"
   ```

2. Expected: each request returns `404` with `{"detail":"Application not found."}`. Ava's record is unchanged.
3. In the browser, open a second tab (each tab has its own `sessionStorage`) and sign in as Ben: he sees only his three applications. Without a token, `curl -i "$BASE/applications"` returns `401`.

## Project structure

```text
backend/
  main.py            FastAPI app, routers, static files, error handlers
  config.py          settings from the environment (JWT, Next Move)
  security.py        Argon2id hashing, JWT creation and checking, get_current_user
  database.py        engine, SessionLocal, Base, get_db
  models.py          User, Application, StatusHistory, APPLICATION_STATUSES
  routers/           HTTP endpoints for auth and applications
  schemas/           Pydantic request and response models
  services/          auth, applications (transitions, history), analytics, advice, logos, errors
alembic/             migration environment and versions/0001_initial_schema.py
alembic.ini
scripts/seed_demo.py demo accounts and data
frontend/
  index.html         single page: auth view and app view
  css/ js/ img/      styles, ES modules (api, auth, status, render, app), images
tests/               conftest.py, API tests, test_database.py
docs/ERD.md          ER diagram and constraint reference
requirements.txt     pinned runtime and test dependencies
requirements-ai.txt  optional Next Move dependency
Dockerfile           application image
compose.yaml         PostgreSQL, application and Caddy (HTTPS) for a server
Caddyfile            Caddy site: SITE_ADDRESS to the application
.env.example         configuration placeholders
```

## Team and contributions

The team has three members. The table shows assigned responsibilities. It will be completed with links to each member's merged pull requests; it does not claim that a person wrote, reviewed or tested a particular file before that work is merged and visible in the history.

| Member | Area | Responsibilities | Merged work |
|---|---|---|---|
| Islambek | Backend and integration | Authentication and JWT, routers, schemas, services and business rules, API tests, base configuration, Next Move, README, integration of all parts, submission | to be linked |
| Asem | Frontend | `frontend/`: pages, forms, API client, UI states, responsive layout, accessibility | to be linked |
| Eraly | Database | `backend/database.py`, `backend/models.py`, Alembic migrations, seed script, `docs/ERD.md`, database tests | to be linked |

Every member is expected to review another member's pull request and to explain the whole request–response flow in the defence.

## AI use

AI assistants were used significantly during development: to compare topic and architecture options and to draft code, tests, documentation and slides. Each member remains responsible for reviewing, testing and understanding what they submit. The full statement, and how it differs from the optional runtime Next Move feature, is in [AI_USE.md](AI_USE.md).

## Security notes

- Passwords: Argon2id via `argon2-cffi`; only the hash is stored.
- Tokens: HS256 JWT signed with `JWT_SECRET`, required `exp` and `sub`, default lifetime 60 minutes.
- Authorization: the owner comes from the token only; every query filters by owner; foreign records return `404`.
- Input: Pydantic v2 validation with unknown fields rejected, plus database `CHECK` and unique constraints.
- Output: the frontend writes API text with `textContent`, so stored notes cannot inject HTML or scripts.
- Errors: clients get `{"detail": ...}` messages, never stack traces.
- Secrets: real values live only in `.env`, which is ignored by Git. `.env.example` has placeholders. The Anthropic key is used only on the server.
- Demo data: invented companies and `example.com` addresses only.
- Logos: the browser asks our server, and the server asks DuckDuckGo's public icon service for the website host only. No user data, token or cookie leaves the server; only small PNG, ICO, GIF, JPEG or WebP images are passed back, never SVG.

## Known limitations

- Logout is client-side; a copied token remains valid until it expires. There are no refresh tokens or server-side revocation.
- No login rate limiting, password reset or email verification.
- The history records status changes only; edits to company, position, deadline or notes are not versioned.
- Deleting an application permanently deletes its history.
- No pagination; fine for a personal list, not for thousands of records.
- Deadlines are dates without time zones. Countdown labels use the browser's local date; Next Move uses the server's date.
- One server, one database container, no backups or monitoring; enough for a course demo, not for real users.
- Not in scope for this topic: scraping, CV uploads, employer accounts, email and automatic applications.

## Submission note

The course handbook expects a shared GitLab repository with a matching source-code archive, and teams of four. This project is developed by three students in a GitHub repository. The final submission format follows whatever the teaching team confirms; this README does not claim any exception.

## Dependency documentation

| Dependency | Relevant documentation |
|---|---|
| Python 3.12 | [`venv`](https://docs.python.org/3.12/library/venv.html), [`secrets` for the JWT secret](https://docs.python.org/3.12/library/secrets.html) |
| FastAPI | [Bigger applications with routers](https://fastapi.tiangolo.com/tutorial/bigger-applications/), [OAuth2 with JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/), [Dependencies with `yield`](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/), [Handling errors](https://fastapi.tiangolo.com/tutorial/handling-errors/), [Static files](https://fastapi.tiangolo.com/tutorial/static-files/), [Testing](https://fastapi.tiangolo.com/tutorial/testing/) |
| Pydantic v2 | [Models](https://docs.pydantic.dev/latest/concepts/models/), [Validators](https://docs.pydantic.dev/latest/concepts/validators/), [`ConfigDict.extra`](https://docs.pydantic.dev/latest/api/config/#pydantic.config.ConfigDict.extra) |
| SQLAlchemy 2.x | [ORM quick start](https://docs.sqlalchemy.org/en/21/orm/quickstart.html), [Transactions](https://docs.sqlalchemy.org/en/21/orm/session_transaction.html), [`Select.with_for_update`](https://docs.sqlalchemy.org/en/21/core/selectable.html#sqlalchemy.sql.expression.Select.with_for_update), [Constraint naming conventions](https://docs.sqlalchemy.org/en/21/core/constraints.html#configuring-constraint-naming-conventions) |
| Alembic | [Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html), [Autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html), [`alembic check`](https://alembic.sqlalchemy.org/en/latest/autogenerate.html#running-alembic-check-to-test-for-new-upgrade-operations), [Naming constraints](https://alembic.sqlalchemy.org/en/latest/naming.html) |
| PostgreSQL 17 | [Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html), [Row-level locks](https://www.postgresql.org/docs/17/explicit-locking.html#LOCKING-ROWS), [Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html), [`createdb`](https://www.postgresql.org/docs/17/app-createdb.html) |
| psycopg 3 | [Installation](https://www.psycopg.org/psycopg3/docs/basic/install.html) |
| argon2-cffi | [`PasswordHasher` API](https://argon2-cffi.readthedocs.io/en/stable/api.html) |
| PyJWT | [Usage: `exp`, `iat`, required claims](https://pyjwt.readthedocs.io/en/stable/usage.html) |
| python-dotenv | [Getting started](https://saurabh-kumar.com/python-dotenv/) |
| email-validator | [Package page](https://pypi.org/project/email-validator/) |
| Uvicorn | [Settings](https://uvicorn.dev/settings/) |
| pytest | [How to invoke pytest](https://docs.pytest.org/en/stable/how-to/usage.html) |
| LangChain Anthropic | [`ChatAnthropic` integration](https://docs.langchain.com/oss/python/integrations/chat/anthropic) |
| Browser APIs | [Using Fetch](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch), [`sessionStorage`](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage), [`textContent`](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent) |
| Mermaid on GitHub | [Creating diagrams](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams) |
