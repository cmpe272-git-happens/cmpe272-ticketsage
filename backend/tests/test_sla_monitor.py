from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.workers.sla_monitor import monitor_slas


class FakeSession:
    def __init__(self, tickets):
        self.tickets = tickets
        self.committed = False

    def scalars(self, _query):
        return self.tickets

    def commit(self):
        self.committed = True


def test_sla_monitor_warns_once_at_eighty_percent(monkeypatch):
    created = datetime(2026, 11, 22, 10, tzinfo=UTC)
    ticket = SimpleNamespace(
        id=1,
        status="new",
        created_at=created,
        sla_due_at=created + timedelta(hours=10),
        sla_warning_sent=False,
        sla_breached=False,
    )
    events = []
    monkeypatch.setattr(
        "app.workers.sla_monitor.publish", lambda event, payload: events.append(event)
    )

    warnings, breaches = monitor_slas(FakeSession([ticket]), created + timedelta(hours=8))

    assert (warnings, breaches) == (1, 0)
    assert events == ["SLAWarning"]
    assert ticket.sla_warning_sent is True


def test_sla_monitor_breaches_once_after_due(monkeypatch):
    created = datetime(2026, 11, 22, 10, tzinfo=UTC)
    ticket = SimpleNamespace(
        id=1,
        status="new",
        created_at=created,
        sla_due_at=created + timedelta(hours=1),
        sla_warning_sent=False,
        sla_breached=False,
    )
    events = []
    monkeypatch.setattr(
        "app.workers.sla_monitor.publish", lambda event, payload: events.append(event)
    )

    warnings, breaches = monitor_slas(FakeSession([ticket]), created + timedelta(hours=2))

    assert (warnings, breaches) == (0, 1)
    assert events == ["SLABreached"]
    assert ticket.sla_breached is True
