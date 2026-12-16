import argparse
import os
from collections import Counter
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from sqlalchemy import delete, select

from backend.database import SessionLocal
from backend.models import APPLICATION_STATUSES, Application, StatusHistory, User

DEMO_DATA = {
    "ava.demo@example.com": [
        ("Quillfern Logic", "Data Analyst Intern", 12, "", [("Planned", 6)]),
        ("Tidequartz Labs", "Backend Developer Intern", 3, "Review the role.", [("Planned", 4)]),
        ("Kestrelmint Robotics", "QA Engineering Intern", -2, "", [("Planned", 20)]),
        ("Plumridge Circuits", "Hardware Intern", -15, "Career fair referral.",
         [("Planned", 25), ("Applied", 18)]),
        ("Lumenbramble Health", "Data Intern", 6, "",
         [("Planned", 10), ("Applied", 4)]),
        ("Cloverquill Ledger", "Analytics Intern", -30, "Prepare a SQL case study.",
         [("Planned", 40), ("Applied", 33), ("Interview", 20)]),
        ("Saltpetal Studio", "Design Intern", -50, "Review start dates.",
         [("Planned", 60), ("Applied", 52), ("Interview", 40), ("Offer", 12)]),
        ("Harborplum Freight", "Operations Intern", -78, "",
         [("Planned", 90), ("Applied", 80), ("Interview", 65), ("Offer", 35), ("Accepted", 30)]),
        ("Fernorbit Energy", "Engineering Intern", -72, "Schedule conflict.",
         [("Planned", 85), ("Applied", 75), ("Interview", 60), ("Offer", 33), ("Declined", 28)]),
        ("Marigoldrift Mobility", "Product Intern", -36, "",
         [("Planned", 45), ("Applied", 38), ("Rejected", 26)]),
        ("Granitebloom Data", "Database Intern", -58, "Practice joins.",
         [("Planned", 70), ("Applied", 62), ("Interview", 48), ("Rejected", 41)]),
    ],
    "ben.demo@example.com": [
        ("Pinequartz Media", "Design Intern", 9, "", [("Planned", 3)]),
        ("Thistlebyte Orchard", "QA Intern", -5, "Portfolio sent.",
         [("Planned", 15), ("Applied", 9)]),
        ("Birchplume Systems", "Software Intern", -20, "Review algorithms.",
         [("Planned", 30), ("Applied", 24), ("Interview", 11)]),
    ],
}


def seed(session, password, reset=False):
    if not password or len(password) < 8:
        raise ValueError("DEMO_PASSWORD must contain at least 8 characters.")

    anchor = datetime.now(UTC).replace(hour=9, minute=30, second=0, microsecond=0)
    counts = Counter()
    hasher = PasswordHasher()
    demo_filter = User.email.in_(list(DEMO_DATA))
    with session.begin():
        if reset:
            session.execute(delete(User).where(demo_filter))
        elif session.scalar(select(User.id).where(demo_filter).limit(1)) is not None:
            print("A demo account already exists. No changes made.")
            return

        for email, records in DEMO_DATA.items():
            user = User(email=email, password_hash=hasher.hash(password),
                        created_at=anchor - timedelta(days=max(row[4][0][1] for row in records)))
            session.add(user)
            for company, position, offset, notes, path in records:
                history = []
                previous = None
                for index, (status, days_ago) in enumerate(path):
                    history.append(StatusHistory(
                        from_status=previous, to_status=status,
                        changed_at=anchor - timedelta(days=days_ago) + timedelta(minutes=index),
                    ))
                    previous = status
                user.applications.append(Application(
                    company=company, position=position, notes=notes,
                    deadline=anchor.date() + timedelta(days=offset),
                    created_at=history[0].changed_at, updated_at=history[-1].changed_at,
                    status=history[-1].to_status, history=history,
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
