"""Create the demo data used by local development: ``python seed.py``."""

from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import SLAPolicy, SupportGroup, User
from app.security import hash_password


def seed() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        groups = {}
        for name in ("Network Ops", "Service Desk", "Cloud", "Identity & Access"):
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


if __name__ == "__main__":
    seed()
