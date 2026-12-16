# Internship Application Tracker database

```mermaid
erDiagram
    users ||--o{ applications : owns
    applications ||--|{ status_history : records
    applications ||--o{ checklist_items : needs
    applications ||--o{ interviews : schedules
    users {
        integer id PK
        varchar email UK
        varchar password_hash
        timestamptz created_at
        varchar full_name
        varchar university
        varchar major
        smallint graduation_year
        varchar target_role
    }
    applications {
        integer id PK
        integer user_id FK
        varchar company
        varchar position
        date deadline
        text notes
        varchar status
        varchar priority
        varchar website
        timestamptz created_at
        timestamptz updated_at
    }
    status_history {
        integer id PK
        integer application_id FK
        varchar from_status
        varchar to_status
        timestamptz changed_at
    }
    interviews {
        integer id PK
        integer application_id FK
        timestamptz scheduled_at
        varchar kind
        varchar interviewer
        varchar location
        text notes
        timestamptz created_at
    }
    checklist_items {
        integer id PK
        integer application_id FK
        varchar label
        boolean done
        timestamptz created_at
    }
```

All columns are `NOT NULL` except `status_history.from_status` and `users.graduation_year`. PostgreSQL generates integer primary keys. Each parent collection uses SQLAlchemy delete-orphan cascade and passive deletes. PostgreSQL cascades deletions through both foreign keys.

## users

| Column | PostgreSQL type | Rules |
|---|---|---|
| id | integer | Primary key |
| email | varchar(254) | Unique, `email = lower(btrim(email))`. The ORM strips whitespace and lowercases input. |
| password_hash | varchar(255) | Writers store an Argon2id PHC string |
| created_at | timestamptz | Server default `now()` |
| full_name, university, major, target_role | varchar(120) | Server default `''` (migration `0005`) |
| graduation_year | smallint | NULL or `BETWEEN 1990 AND 2100` (migration `0005`) |

## applications

| Column | PostgreSQL type | Rules |
|---|---|---|
| id | integer | Primary key |
| user_id | integer | References users.id ON DELETE CASCADE |
| company | varchar(120) | `char_length(btrim(company)) > 0` |
| position | varchar(120) | `char_length(btrim(position)) > 0` |
| deadline | date | Required calendar date |
| notes | text | ORM and server default `''`, `char_length(notes) <= 2000` |
| status | varchar(20) | Allowed status, server default `Planned` |
| priority | varchar(10) | `Dream`, `Target` or `Backup`, server default `Target` (migration `0002`) |
| website | varchar(253) | Empty or a lowercase host such as `stripe.com`, server default `''` (migration `0006`) |
| created_at | timestamptz | Server default `now()` |
| updated_at | timestamptz | Server default `now()`, SQLAlchemy sets `now()` on update unless supplied |

## status_history

| Column | PostgreSQL type | Rules |
|---|---|---|
| id | integer | Primary key |
| application_id | integer | References applications.id ON DELETE CASCADE |
| from_status | varchar(20) | Allowed status or NULL for creation |
| to_status | varchar(20) | Allowed status, different from any non-null from_status |
| changed_at | timestamptz | Server default `now()` |

## checklist_items

Added by migration `0003`. One row per document or task an application needs.

| Column | PostgreSQL type | Rules |
|---|---|---|
| id | integer | Primary key |
| application_id | integer | References applications.id ON DELETE CASCADE |
| label | varchar(80) | `char_length(btrim(label)) > 0`; the service rejects a second label that differs only in case and caps a list at 20 items while holding the application row lock |
| done | boolean | Server default `false` |
| created_at | timestamptz | Server default `now()` |

## interviews

Added by migration `0004`. The service accepts a new interview only when the application is no longer `Planned`.

| Column | PostgreSQL type | Rules |
|---|---|---|
| id | integer | Primary key |
| application_id | integer | References applications.id ON DELETE CASCADE |
| scheduled_at | timestamptz | Required; the API accepts only date-times with a time zone and returns UTC |
| kind | varchar(20) | `Phone screen`, `Technical`, `HR`, `Onsite` or `Final` |
| interviewer | varchar(120) | Server default `''` |
| location | varchar(200) | Server default `''`; a place or a meeting link |
| notes | text | Server default `''`, `char_length(notes) <= 1000` |
| created_at | timestamptz | Server default `now()` |

## Constraints and indexes

| Name | Purpose |
|---|---|
| pk_users | Identifies an account by id |
| uq_users_email | Prevents duplicate registrations even under concurrent inserts |
| ck_users_email_normalised | Rejects unnormalised email from direct SQL writes |
| ck_users_graduation_year_range | Keeps the graduation year between 1990 and 2100 |
| pk_applications | Identifies an application by id |
| fk_applications_user_id_users | Requires an existing owner and cascades account deletion |
| ck_applications_company_nonblank | Rejects empty or space-only company names |
| ck_applications_position_nonblank | Rejects empty or space-only positions |
| ck_applications_notes_length | Caps notes at 2,000 characters |
| ck_applications_status | Restricts current status to the seven allowed values |
| ck_applications_priority | Restricts priority to Dream, Target or Backup |
| ck_applications_website_host | Keeps website empty or a lowercase host without scheme, path or port |
| ix_applications_user_id_status | Supports filtering by (user_id, status) |
| ix_applications_user_id_deadline | Supports listing by (user_id, deadline) |
| pk_status_history | Identifies an event and breaks timestamp ties |
| fk_status_history_application_id_applications | Requires an existing application and cascades its deletion |
| ck_status_history_from_status | Rejects invalid non-null starting values |
| ck_status_history_to_status | Rejects invalid destination values |
| ck_status_history_status_changed | Requires a change when a previous status is present |
| ix_status_history_application_id_changed_at | Supports timeline reads by (application_id, changed_at) |
| pk_interviews | Identifies an interview |
| fk_interviews_application_id_applications | Requires an existing application and cascades its deletion |
| ck_interviews_kind | Restricts the type to the five allowed values |
| ck_interviews_notes_length | Caps preparation notes at 1,000 characters |
| ix_interviews_application_id_scheduled_at | Supports one application's interviews in time order |
| pk_checklist_items | Identifies a checklist item |
| fk_checklist_items_application_id_applications | Requires an existing application and cascades its deletion |
| ck_checklist_items_label_nonblank | Rejects empty or space-only labels |
| ix_checklist_items_application_id | Supports reading one application's checklist |

## Status changes and ownership

The seven allowed values are Planned, Applied, Interview, Offer, Accepted, Declined and Rejected. A varchar with a CHECK constraint validates membership and lets a migration replace the constraint when the list changes.

| Current status | Allowed next statuses |
|---|---|
| Planned | Applied |
| Applied | Interview, Rejected |
| Interview | Offer, Rejected |
| Offer | Accepted, Declined |
| Accepted, Declined, Rejected | None |

The service must create the application and its first NULL → Planned event together. It ensures that only the first event has a null source and that each application has at least one event. The timeline orders changes by changed_at, then id.

For a status request, the frontend calls FastAPI. The route obtains a session from get_db(). The service filters by the authenticated owner and application id, locks the row with with_for_update(), validates the transition, updates the status and inserts the event in one transaction. PostgreSQL commits both writes together or rolls both back. The service returns the result through FastAPI to the frontend, and get_db() closes the session. PostgreSQL retains committed data across backend restarts.

Foreign keys enforce ownership links. The service must scope every read and write to the current user, returning 404 for inaccessible records and 409 for invalid transitions. Input validation rejects unknown values with 422. Duplicate registration maps the unique constraint violation to 409.

## Run from the repository root

Use Python 3.12+, SQLAlchemy 2.x, Alembic, psycopg[binary] 3, argon2-cffi, python-dotenv and pytest. Create two empty PostgreSQL 17 databases on your configured local server. Use unused names for a fresh run.

```bash
createdb internship_tracker
createdb internship_tracker_test
```

Set DATABASE_URL and TEST_DATABASE_URL to separate postgresql+psycopg URLs for these databases. Set DEMO_PASSWORD privately to a demo-only value of at least eight characters. The tests rebuild the test schema and erase its rows.

```bash
alembic upgrade head
alembic current
alembic check
```

On an empty disposable database only, verify the reverse migration before seeding. Downgrading drops the three tables and their data.

```bash
alembic downgrade base
alembic upgrade head
alembic check
python -m scripts.seed_demo
python -m scripts.seed_demo
python -m scripts.seed_demo --reset
python -m pytest tests/test_database.py -q
```

The second seed skips existing demo accounts. Reset replaces only ava.demo@example.com and ben.demo@example.com. A PostgreSQL advisory lock makes parallel seed runs wait, so only one of them creates the demo data. In psql on the development database, verify the schema, counts and hash format without displaying any hashes.

```sql
\d+ applications
SELECT status, count(*) FROM applications GROUP BY status;
SELECT u.email, count(a.id) FROM users u LEFT JOIN applications a ON a.user_id = u.id GROUP BY u.email;
SELECT bool_and(password_hash LIKE '$argon2id$%') FROM users;
```

Expect 11 applications for Ava, three for Ben and all seven statuses across the dataset. The rollback test demonstrates that an invalid history insert leaves no partial application. The test module rejects identical development and test URLs before running migrations.
