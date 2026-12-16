import argparse
import os
from collections import Counter
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from sqlalchemy import delete, func, select

from backend.database import SessionLocal
from backend.models import APPLICATION_STATUSES, Application, ChecklistItem, Interview, StatusHistory, User

SEED_LOCK_KEY = 225_011

DEMO_DATA = {
    "ava.demo@example.com": [
        ("Bluepeak Labs", "Data Analyst Intern", 12, "Prepare a SQL case study.", [("Planned", 6)]),
        ("Kestrel Robotics", "Embedded Software Intern", 3, "Cover letter draft is ready.",
         [("Planned", 4)]),
        ("Lumenfield Health", "QA Engineering Intern", -2, "", [("Planned", 20)]),
        ("Orchard Ledger", "Backend Developer Intern", -15, "Referral from the career fair.",
         [("Planned", 25), ("Applied", 18)]),
        ("Saltmarsh Studio", "Frontend Developer Intern", 6, "",
         [("Planned", 10), ("Applied", 4)]),
        ("Tidewater Freight", "Operations Analyst Intern", -30,
         "Second interview with the logistics team.",
         [("Planned", 40), ("Applied", 33), ("Interview", 20)]),
        ("Fernhill Energy", "Data Engineering Intern", -50,
         "Offer letter expires at the end of the month.",
         [("Planned", 60), ("Applied", 52), ("Interview", 40), ("Offer", 12)]),
        ("Quillstone Software", "Backend Developer Intern", -78,
         "Start date confirmed for the summer term.",
         [("Planned", 90), ("Applied", 80), ("Interview", 65), ("Offer", 35), ("Accepted", 30)]),
        ("Marigold Mobility", "Mobile Developer Intern", -72, "",
         [("Planned", 85), ("Applied", 75), ("Interview", 60), ("Offer", 33), ("Declined", 28)]),
        ("Ridgeway Data", "Machine Learning Intern", -36, "Ask for feedback on the take-home task.",
         [("Planned", 45), ("Applied", 38), ("Rejected", 26)]),
        ("Harborpine Media", "QA Engineering Intern", -58, "",
         [("Planned", 70), ("Applied", 62), ("Interview", 48), ("Rejected", 41)]),
    ],
    "ben.demo@example.com": [
        ("Granitegate Security", "Security Analyst Intern", 9,
         "Read the team's public engineering blog.", [("Planned", 3)]),
        ("Bluepeak Labs", "Backend Developer Intern", -5, "",
         [("Planned", 15), ("Applied", 9)]),
        ("Kestrel Robotics", "QA Engineering Intern", -20, "Prepare questions about the test lab.",
         [("Planned", 30), ("Applied", 24), ("Interview", 11)]),
    ],
}

DEMO_PRIORITIES = {
    "Kestrel Robotics": "Dream",
    "Fernhill Energy": "Dream",
    "Quillstone Software": "Dream",
    "Granitegate Security": "Dream",
    "Lumenfield Health": "Backup",
    "Harborpine Media": "Backup",
    "Marigold Mobility": "Backup",
}

DEMO_CHECKLISTS = {
    ("ava.demo@example.com", "Kestrel Robotics"): [("CV", True), ("Cover letter", False), ("Transcript", False)],
    ("ava.demo@example.com", "Bluepeak Labs"): [("CV", True), ("SQL portfolio", False)],
    ("ava.demo@example.com", "Tidewater Freight"): [("CV", True), ("Cover letter", True), ("References", False)],
    ("ava.demo@example.com", "Fernhill Energy"): [("CV", True), ("Cover letter", True), ("Transcript", True)],
    ("ben.demo@example.com", "Granitegate Security"): [("CV", True), ("Cover letter", False)],
}

DEMO_INTERVIEWS = {
    ("ava.demo@example.com", "Tidewater Freight"): [
        ("Phone screen", -20, 6, "Recruiter, Tidewater Freight", "Phone call"),
        ("Technical", 3, 5, "Logistics analytics team", "https://meet.example.com/tidewater"),
    ],
    ("ava.demo@example.com", "Fernhill Energy"): [
        ("HR", -40, 8, "People team", "https://meet.example.com/fernhill"),
        ("Final", -15, 7, "Head of data engineering", "Fernhill office, floor 4"),
    ],
    ("ava.demo@example.com", "Quillstone Software"): [
        ("Technical", -65, 9, "Backend team lead", "https://meet.example.com/quillstone"),
    ],
    ("ava.demo@example.com", "Harborpine Media"): [
        ("Technical", -48, 10, "QA lead", "Harborpine studio"),
    ],
    ("ben.demo@example.com", "Kestrel Robotics"): [
        ("Technical", 6, 4, "Test lab engineers", "Kestrel Robotics test lab"),
    ],
}

DEMO_PROFILES = {
    "ava.demo@example.com": {
        "full_name": "Ava Demo",
        "university": "Demo University of Technology",
        "major": "Computer Science",
        "graduation_year": 2027,
        "target_role": "Data or backend internship",
    },
    "ben.demo@example.com": {
        "full_name": "Ben Demo",
        "university": "Demo University of Technology",
        "major": "Information Security",
        "graduation_year": 2028,
        "target_role": "Security analyst internship",
    },
}


def seed(session, password, reset=False):
    if not password or len(password) < 8:
        raise ValueError("DEMO_PASSWORD must contain at least 8 characters.")

    anchor = datetime.now(UTC).replace(hour=9, minute=30, second=0, microsecond=0)
    counts = Counter()
    hasher = PasswordHasher()
    demo_filter = User.email.in_(list(DEMO_DATA))
    with session.begin():
        session.execute(select(func.pg_advisory_xact_lock(SEED_LOCK_KEY)))
        if reset:
            session.execute(delete(User).where(demo_filter))
        elif session.scalar(select(User.id).where(demo_filter).limit(1)) is not None:
            print("A demo account already exists. No changes made.")
            return

        for email, records in DEMO_DATA.items():
            user = User(email=email, password_hash=hasher.hash(password),
                        created_at=anchor - timedelta(days=max(row[4][0][1] for row in records)),
                        **DEMO_PROFILES[email])
            session.add(user)
            for company, position, offset, notes, path in records:
                history = []
                previous = None
                for index, (status, days_ago) in enumerate(path):
                    history.append(StatusHistory(
                        from_status=previous, to_status=status,
                        changed_at=anchor - timedelta(days=days_ago) + timedelta(minutes=5 * index),
                    ))
                    previous = status
                user.applications.append(Application(
                    company=company, position=position, notes=notes,
                    priority=DEMO_PRIORITIES.get(company, "Target"),
                    deadline=anchor.date() + timedelta(days=offset),
                    created_at=history[0].changed_at, updated_at=history[-1].changed_at,
                    status=history[-1].to_status, history=history,
                    checklist=[
                        ChecklistItem(label=label, done=done, created_at=history[0].changed_at)
                        for label, done in DEMO_CHECKLISTS.get((email, company), [])
                    ],
                    interviews=[
                        Interview(
                            kind=kind, interviewer=interviewer, location=location,
                            scheduled_at=anchor.replace(hour=hour, minute=0) + timedelta(days=days),
                        )
                        for kind, days, hour, interviewer, location in DEMO_INTERVIEWS.get((email, company), [])
                    ],
                ))
                counts[history[-1].to_status] += 1

    print("Created", ", ".join(DEMO_DATA))
    print(", ".join(f"{status} {counts[status]}" for status in APPLICATION_STATUSES))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    password = os.getenv("DEMO_PASSWORD")
    if not password or len(password) < 8:
        raise SystemExit("DEMO_PASSWORD must contain at least 8 characters.")
    with SessionLocal() as session:
        seed(session, password, reset=args.reset)


if __name__ == "__main__":
    main()
