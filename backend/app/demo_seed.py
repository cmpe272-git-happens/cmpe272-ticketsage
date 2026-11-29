"""Demo data for the live presentation: named personas and realistic tickets in every state.

Run it with ``python seed.py --demo`` (``--reset`` rebuilds the demo tickets). All times are
relative to the moment the seed runs, so a few open tickets are always close to, or past,
their SLA, and re-seeding right before the demo gives fresh SLA timers.

Demo tickets use their own number range (``INC-5001``, ``REQ-5003``, ...), which the API's
``1000 + id`` numbering never reaches, so a reset touches only seeded tickets.
"""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Notification,
    SLAPolicy,
    SupportGroup,
    Ticket,
    TicketComment,
    TicketStatusHistory,
    User,
)
from app.security import hash_password
from app.taxonomy import TicketStatus

DEMO_PASSWORD = "ticketsage"
DEMO_NUMBER_START = 5001


@dataclass(frozen=True)
class Persona:
    key: str
    name: str
    email: str
    role: str
    group: str | None = None


# Employees file tickets; each agent works one support group; the admin plays the IT manager
# (there is no separate manager role) and approves service requests.
PERSONAS = (
    Persona("priya", "Priya Patel", "priya.patel@ticketsage.local", "employee"),
    Persona("marcus", "Marcus Chen", "marcus.chen@ticketsage.local", "employee"),
    Persona("elena", "Elena Rossi", "elena.rossi@ticketsage.local", "employee"),
    Persona("sam", "Sam Rivera", "sam.rivera@ticketsage.local", "agent", "Network Ops"),
    Persona("aisha", "Aisha Khan", "aisha.khan@ticketsage.local", "agent", "Service Desk"),
    Persona("diego", "Diego Morales", "diego.morales@ticketsage.local", "agent", "Cloud"),
    Persona("jordan", "Jordan Lee", "jordan.lee@ticketsage.local", "agent", "Identity & Access"),
    Persona("morgan", "Morgan Blake", "morgan.blake@ticketsage.local", "admin"),
)


@dataclass(frozen=True)
class DemoComment:
    author: str
    body: str
    internal: bool = False


@dataclass(frozen=True)
class DemoTicket:
    type: str
    title: str
    description: str
    category: str
    priority: str
    status: TicketStatus
    requester: str
    group: str
    created_ago: timedelta
    assignee: str | None = None
    comments: tuple[DemoComment, ...] = field(default_factory=tuple)


def _hours(value: float) -> timedelta:
    return timedelta(hours=value)


S = TicketStatus

# SLA resolution targets from the seed: low 72 h, medium 24 h, high 8 h, critical 2 h.
# `created_ago` is chosen against those targets, so the open tickets below include some well
# within SLA, four past 80% (the SLA monitor warns on its next run), one that crosses 80%
# about six minutes after seeding (a live SLA warning for the demo) and two already breached.
# fmt: off
DEMO_TICKETS = (
    # --- New: triaged into a group, nobody has picked them up yet ---
    DemoTicket(
        "incident", "Outlook keeps asking for my password",
        "Since this morning Outlook on my laptop prompts for my password every few minutes, "
        "even though webmail works fine.",
        "email", "medium", S.NEW, "marcus", "Service Desk", _hours(0.5),
    ),
    DemoTicket(
        "incident", "Printer on floor 3 shows offline",
        "The shared printer next to the kitchen on floor 3 shows as offline for everyone on "
        "our team. Power cycling it did not help.",
        "hardware", "low", S.NEW, "elena", "Service Desk", _hours(2),
    ),
    DemoTicket(
        "request", "Need access to the Finance shared drive",
        "I moved to the FP&A team and need read/write access to the Finance shared drive. "
        "My manager is Morgan Blake.",
        "access", "medium", S.NEW, "priya", "Identity & Access", _hours(1),
    ),
    DemoTicket(
        "incident", "Production VM not reachable over SSH",
        "The reporting VM in us-west-2 stopped answering SSH and HTTP about 20 minutes ago. "
        "Nightly reports for the sales team depend on it.",
        "cloud", "critical", S.NEW, "marcus", "Cloud", _hours(1.7),
    ),
    DemoTicket(
        "incident", "Suspicious sign-in alert from another country",
        "I got an email saying someone signed into my account from a country I have never "
        "visited. I did not do this.",
        "security", "high", S.NEW, "elena", "Identity & Access", _hours(0.2),
    ),
    # --- Assigned ---
    DemoTicket(
        "incident", "Wi-Fi drops every few minutes in building B",
        "My laptop keeps disconnecting from the corporate Wi-Fi in building B, second floor. "
        "Other people near the windows have the same problem.",
        "network", "high", S.ASSIGNED, "priya", "Network Ops", _hours(6.8), "sam",
        (DemoComment("sam", "Looking at the access points on B2 now."),),
    ),
    DemoTicket(
        "request", "New laptop for incoming engineer",
        "A new engineer starts on Monday and needs a standard developer laptop set up.",
        "hardware", "medium", S.ASSIGNED, "elena", "Service Desk", _hours(5), "aisha",
    ),
    DemoTicket(
        "request", "Grant AWS read-only role for analytics account",
        "Please give me the read-only role in the analytics AWS account so I can look at "
        "CloudWatch dashboards.",
        "cloud", "low", S.ASSIGNED, "marcus", "Cloud", _hours(20), "diego",
    ),
    DemoTicket(
        "incident", "Account locked out after password change",
        "I changed my password yesterday and now my account is locked on every device.",
        "access", "high", S.ASSIGNED, "priya", "Identity & Access", _hours(3), "jordan",
    ),
    # --- In progress ---
    DemoTicket(
        "incident", "VPN disconnects on hotel Wi-Fi",
        "When I travel, the VPN connects and then drops after a minute on hotel Wi-Fi. "
        "It works fine at home.",
        "network", "medium", S.IN_PROGRESS, "marcus", "Network Ops", _hours(10), "sam",
        (
            DemoComment("sam", "Can you try the TCP 443 profile in the VPN client?"),
            DemoComment("marcus", "Trying it tonight from the hotel."),
            DemoComment("sam", "Gateway logs show MTU fragmentation on this user.", True),
        ),
    ),
    DemoTicket(
        "incident", "Excel crashes when opening macros",
        "Excel closes as soon as I open the monthly budget workbook that has macros.",
        "software", "medium", S.IN_PROGRESS, "elena", "Service Desk", _hours(21), "aisha",
        (DemoComment("aisha", "Running an Office repair remotely, please keep the laptop on."),),
    ),
    DemoTicket(
        "incident", "S3 access denied on data-lake bucket",
        "Our ETL job fails with AccessDenied when writing to the data-lake bucket since the "
        "policy change last week.",
        "cloud", "high", S.IN_PROGRESS, "priya", "Cloud", _hours(7.2), "diego",
        (DemoComment("diego", "The bucket policy is missing the new role ARN.", True),),
    ),
    DemoTicket(
        "incident", "Company website down for customers",
        "Customers report the public website returns 502 errors. Started about an hour ago.",
        "cloud", "critical", S.IN_PROGRESS, "marcus", "Cloud", _hours(2.5), "diego",
        (
            DemoComment("diego", "Major incident opened, status page updated."),
            DemoComment("morgan", "Please post an update every 30 minutes.", True),
        ),
    ),
    DemoTicket(
        "request", "Set up MFA on my new phone",
        "I replaced my phone and need to move my MFA authenticator to the new one.",
        "access", "low", S.IN_PROGRESS, "elena", "Identity & Access", _hours(4), "jordan",
    ),
    # --- Escalated ---
    DemoTicket(
        "incident", "Shared mailbox emails missing",
        "About two days of email is missing from the support@ shared mailbox.",
        "email", "high", S.ESCALATED, "priya", "Service Desk", _hours(9), "aisha",
        (DemoComment("aisha", "Escalating to the messaging team for a mailbox trace.", True),),
    ),
    DemoTicket(
        "incident", "Phishing email clicked by several users",
        "Several people in sales clicked a link in a fake invoice email this morning.",
        "security", "critical", S.ESCALATED, "elena", "Identity & Access", _hours(1.5),
        "jordan",
        (DemoComment("jordan", "Resetting passwords for the affected users now.", True),),
    ),
    # --- Resolved ---
    DemoTicket(
        "incident", "VPN fails after password change",
        "The VPN client rejects my login since I changed my password this morning.",
        "network", "high", S.RESOLVED, "priya", "Network Ops", _hours(26), "sam",
        (
            DemoComment("sam", "Please sign out of the VPN client and sign in again with the "
                        "new password; the client caches the old one."),
            DemoComment("priya", "That fixed it, thanks!"),
        ),
    ),
    DemoTicket(
        "incident", "Laptop running very slow",
        "My laptop takes ten minutes to start and apps freeze all the time.",
        "hardware", "medium", S.RESOLVED, "marcus", "Service Desk", _hours(30), "aisha",
        (DemoComment("aisha", "Removed startup items and installed the pending OS update."),),
    ),
    DemoTicket(
        "request", "Temporary admin rights to install a driver",
        "I need admin rights for an hour to install the driver for a lab instrument.",
        "access", "low", S.RESOLVED, "elena", "Identity & Access", _hours(50), "jordan",
    ),
    DemoTicket(
        "incident", "Teams calendar not syncing",
        "Meetings I accept in Outlook do not show up in Teams.",
        "software", "low", S.RESOLVED, "priya", "Service Desk", _hours(40), "aisha",
    ),
    # --- Closed ---
    DemoTicket(
        "incident", "Docker Desktop will not start",
        "Docker Desktop hangs on 'Starting the Docker engine' after the last update.",
        "software", "medium", S.CLOSED, "marcus", "Service Desk", _hours(70), "aisha",
        (DemoComment("aisha", "Reset WSL and reinstalled Docker Desktop 4.x."),),
    ),
    DemoTicket(
        "request", "Firewall rule for new reporting server",
        "Please open TCP 5432 from the reporting subnet to the analytics database.",
        "network", "medium", S.CLOSED, "priya", "Network Ops", _hours(60), "sam",
    ),
    DemoTicket(
        "incident", "Cloud cost alert on dev account",
        "We got a budget alert on the dev AWS account: spend is 3x normal this week.",
        "cloud", "high", S.CLOSED, "marcus", "Cloud", _hours(48), "diego",
        (DemoComment("diego", "Stopped an orphaned GPU instance left running by a test."),),
    ),
    DemoTicket(
        "request", "Name change on my account",
        "I got married and my last name changed; please update my email and directory name.",
        "access", "low", S.CLOSED, "elena", "Identity & Access", _hours(68), "jordan",
    ),
)
# fmt: on

# The status path a ticket took to reach its current status.
_STATUS_PATHS: dict[TicketStatus, tuple[TicketStatus, ...]] = {
    S.NEW: (),
    S.ASSIGNED: (S.ASSIGNED,),
    S.IN_PROGRESS: (S.ASSIGNED, S.IN_PROGRESS),
    S.ESCALATED: (S.ASSIGNED, S.IN_PROGRESS, S.ESCALATED),
    S.RESOLVED: (S.ASSIGNED, S.IN_PROGRESS, S.RESOLVED),
    S.CLOSED: (S.ASSIGNED, S.IN_PROGRESS, S.RESOLVED, S.CLOSED),
}

_STATUS_LABELS = {S.ASSIGNED: "assigned", S.IN_PROGRESS: "in progress", S.ESCALATED: "escalated"}


def demo_number(index: int, ticket_type: str) -> str:
    """Ticket number for the ``index``-th demo ticket (``INC-5001``, ``REQ-5003``, ...)."""
    return f"{'INC' if ticket_type == 'incident' else 'REQ'}-{DEMO_NUMBER_START + index}"


def demo_numbers() -> list[str]:
    return [demo_number(i, spec.type) for i, spec in enumerate(DEMO_TICKETS)]


def seed_personas(db: Session) -> dict[str, User]:
    """Create the demo personas if they don't exist; return them by key."""
    groups = {group.name: group for group in db.scalars(select(SupportGroup))}
    users = {}
    for persona in PERSONAS:
        user = db.scalar(select(User).where(User.email == persona.email))
        if user is None:
            user = User(
                name=persona.name,
                email=persona.email,
                password_hash=hash_password(DEMO_PASSWORD),
                role=persona.role,
                group_id=groups[persona.group].id if persona.group else None,
            )
            db.add(user)
            db.flush()
        users[persona.key] = user
    return users


def reset_demo_tickets(db: Session) -> int:
    """Delete the seeded demo tickets and everything attached to them; return how many."""
    ids = list(db.scalars(select(Ticket.id).where(Ticket.number.in_(demo_numbers()))))
    if not ids:
        return 0
    db.execute(delete(Notification).where(Notification.ticket_id.in_(ids)))
    db.execute(
        delete(AuditLog).where(AuditLog.entity_type == "ticket", AuditLog.entity_id.in_(ids))
    )
    db.execute(delete(TicketComment).where(TicketComment.ticket_id.in_(ids)))
    db.execute(delete(TicketStatusHistory).where(TicketStatusHistory.ticket_id.in_(ids)))
    db.execute(delete(Ticket).where(Ticket.id.in_(ids)))
    return len(ids)


def seed_demo(db: Session, now: datetime | None = None, reset: bool = False) -> int:
    """Create the demo personas and tickets; return how many tickets were created.

    Without ``reset``, does nothing if the demo tickets already exist, so it is safe to
    re-run. With ``reset``, rebuilds them so the SLA timers start from ``now`` again.
    """
    now = now or datetime.now(UTC)
    users = seed_personas(db)
    if reset:
        reset_demo_tickets(db)
    elif db.scalar(select(Ticket.id).where(Ticket.number.in_(demo_numbers())).limit(1)):
        return 0

    groups = {group.name: group for group in db.scalars(select(SupportGroup))}
    sla_minutes = {
        policy.priority: policy.resolution_minutes for policy in db.scalars(select(SLAPolicy))
    }
    for index, spec in enumerate(DEMO_TICKETS):
        _create_ticket(db, index, spec, now, users, groups, sla_minutes)
    return len(DEMO_TICKETS)


def _create_ticket(
    db: Session,
    index: int,
    spec: DemoTicket,
    now: datetime,
    users: dict[str, User],
    groups: dict[str, SupportGroup],
    sla_minutes: dict[str, int],
) -> None:
    created = now - spec.created_ago
    due = created + timedelta(minutes=sla_minutes[spec.priority])
    requester = users[spec.requester]
    assignee = users[spec.assignee] if spec.assignee else None
    path = _STATUS_PATHS[spec.status]
    done = spec.status in (S.RESOLVED, S.CLOSED)
    # Finished tickets met their SLA; open ones moved along steadily until a few minutes ago.
    end = min(due, now) if done else now - timedelta(minutes=5)
    step = (end - created) / (len(path) + 1)
    times = [created + step * (n + 1) for n in range(len(path))]
    breached = not done and due <= now

    ticket = Ticket(
        number=demo_number(index, spec.type),
        type=spec.type,
        title=spec.title,
        description=spec.description,
        category=spec.category,
        priority=spec.priority,
        status=spec.status,
        requester_id=requester.id,
        assignee_id=assignee.id if assignee else None,
        group_id=groups[spec.group].id,
        sla_due_at=due,
        # The SLA monitor raises warnings for the near-breach tickets on its next run;
        # breached ones are marked already so the dashboard counts them right away.
        sla_warning_sent=breached,
        sla_breached=breached,
        created_at=created,
        resolved_at=times[path.index(S.RESOLVED)] if S.RESOLVED in path else None,
        closed_at=times[path.index(S.CLOSED)] if S.CLOSED in path else None,
    )
    db.add(ticket)
    db.flush()

    def log(actor: User | None, action: str, at: datetime, details: dict) -> None:
        db.add(
            AuditLog(
                actor_id=actor.id if actor else None,
                action=action,
                entity_type="ticket",
                entity_id=ticket.id,
                details=json.dumps(details),
                created_at=at,
            )
        )

    def notify(user: User | None, event_type: str, message: str, at: datetime) -> None:
        if user is None:
            return
        # Anything older than a day has been read; recent news is still unread in the bell.
        db.add(
            Notification(
                user_id=user.id,
                ticket_id=ticket.id,
                event_id=uuid4(),
                event_type=event_type,
                message=message,
                read=now - at > timedelta(days=1),
                created_at=at,
            )
        )

    # The number people see on every page (INC-5006), as the notification worker writes it (#199).
    ref = ticket.number
    log(requester, "ticket.created", created, {"number": ticket.number})
    notify(requester, "TicketCreated", f'We received your ticket {ref} "{spec.title}".', created)

    worker = assignee or requester
    previous: TicketStatus = S.NEW
    for status, at in zip(path, times, strict=True):
        if status == S.ASSIGNED:
            log(
                worker,
                "ticket.assigned",
                at,
                {"assignee_id": ticket.assignee_id, "group_id": ticket.group_id},
            )
            notify(assignee, "TicketAssigned", f"Ticket {ref} was assigned to you.", at)
            notify(
                requester, "TicketAssigned", f"Your ticket {ref} was assigned to {spec.group}.", at
            )
        db.add(
            TicketStatusHistory(
                ticket_id=ticket.id,
                from_status=previous,
                to_status=status,
                changed_by=worker.id,
                changed_at=at,
            )
        )
        log(worker, "ticket.status_changed", at, {"from": previous, "to": status})
        if status == S.RESOLVED:
            notify(requester, "TicketResolved", f"Your ticket {ref} was resolved.", at)
        elif status == S.CLOSED:
            notify(requester, "TicketClosed", f"Your ticket {ref} was closed.", at)
        elif status != S.ASSIGNED:
            notify(
                requester,
                "TicketStatusChanged",
                f"Your ticket {ref} is now {_STATUS_LABELS[status]}.",
                at,
            )
        previous = status

    # Comments fall between the first status change and the last one (or now).
    first = times[0] if times else created
    last = times[-1] if times else end
    for n, comment in enumerate(spec.comments):
        at = first + (last - first) * (n + 1) / (len(spec.comments) + 1)
        author = users[comment.author]
        entry = TicketComment(
            ticket_id=ticket.id,
            author_id=author.id,
            body=comment.body,
            is_internal=comment.internal,
            created_at=at,
        )
        db.add(entry)
        db.flush()
        log(author, "ticket.comment_added", at, {"comment_id": entry.id})
        if not comment.internal and author is not requester:
            notify(requester, "CommentAdded", f"New comment on your ticket {ref}.", at)

    if breached:
        log(None, "ticket.sla_breached", due, {"due_at": due.isoformat()})
        notify(assignee, "SLABreached", f"SLA breached: ticket {ref} is overdue.", due)
