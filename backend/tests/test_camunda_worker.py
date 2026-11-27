from types import SimpleNamespace

from app.workers import camunda


class FakeDb:
    def __init__(self, ticket):
        self.ticket = ticket

    def scalar(self, _query):
        return self.ticket


class FakeSessionLocal:
    def __init__(self, db):
        self.db = db

    def begin(self):
        return self

    def __enter__(self):
        return self.db

    def __exit__(self, *_args):
        return False


def test_external_worker_fulfils_and_closes_requests(monkeypatch):
    ticket = SimpleNamespace(id=42, workflow_status="approved")
    tasks = [
        {
            "id": "task-1",
            "topicName": "fulfill_request",
            "processVariables": {"ticketId": {"value": 42}},
        },
        {
            "id": "task-2",
            "topicName": "close_request",
            "processVariables": {"ticketId": {"value": 42}},
        },
    ]
    completed = []
    monkeypatch.setattr(camunda, "fetch_and_lock", lambda: tasks)
    monkeypatch.setattr(
        camunda, "complete", lambda task_id, variables=None: completed.append(task_id)
    )
    monkeypatch.setattr(camunda, "SessionLocal", FakeSessionLocal(FakeDb(ticket)))

    assert camunda.process_once() == 2
    assert completed == ["task-1", "task-2"]
    assert ticket.workflow_status == "closed"
