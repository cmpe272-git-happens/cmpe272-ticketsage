"""Create the data used by local development and the demo.

python seed.py                  # users, support groups and SLA policies
python seed.py --demo           # plus demo personas and tickets in every state
python seed.py --demo --reset   # rebuild the demo tickets (fresh SLA timers)
"""

import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Base, SessionLocal, engine
from app.demo_seed import seed_demo
from app.models import SLAPolicy, SupportGroup, User
from app.security import hash_password
from app.taxonomy import SUPPORT_GROUPS


def seed_base(db: Session) -> None:
    """Create the support groups, the numbered test accounts and the SLA policies."""
    groups = {}
    for name in SUPPORT_GROUPS:
        group = db.scalar(select(SupportGroup).where(SupportGroup.name == name))
        if group is None:
            group = SupportGroup(name=name)
            db.add(group)
            db.flush()
        groups[name] = group
    for role, group_name in (
        ("employee", None),
        ("agent", "Service Desk"),
        ("admin", "Identity & Access"),
    ):
        for index in range(1, 4):
            email = f"{role}{index}@ticketsage.local"
            if db.scalar(select(User).where(User.email == email)) is None:
                db.add(
                    User(
                        name=f"Demo {role.title()} {index}",
                        email=email,
                        password_hash=hash_password("ticketsage"),
                        role=role,
                        group_id=groups[group_name].id if group_name else None,
                    )
                )
    for priority, response, resolution in (
        ("low", 480, 4320),
        ("medium", 240, 1440),
        ("high", 60, 480),
        ("critical", 15, 120),
    ):
        if db.scalar(select(SLAPolicy).where(SLAPolicy.priority == priority)) is None:
            db.add(
                SLAPolicy(
                    priority=priority, response_minutes=response, resolution_minutes=resolution
                )
            )
    db.flush()


def seed(demo: bool = False, reset: bool = False) -> None:
    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        seed_base(db)
        if demo:
            created = seed_demo(db, reset=reset)
            if created:
                print(f"Created {created} demo tickets.")
            else:
                print("Demo tickets already exist; use --reset to rebuild them.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--demo", action="store_true", help="add demo personas and tickets")
    parser.add_argument(
        "--reset", action="store_true", help="with --demo: delete and rebuild the demo tickets"
    )
    args = parser.parse_args()
    if args.reset and not args.demo:
        parser.error("--reset only works with --demo")
    seed(demo=args.demo, reset=args.reset)
