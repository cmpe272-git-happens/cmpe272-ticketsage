"""/metrics, request ids and JSON logs (issue #43). No database or network needed."""

import io
import json
import logging
import sys

import pytest
from botocore.exceptions import EndpointConnectionError
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app.ai.classify import build_ticket_text, classify
from app.ai.llm.base import LLMError
from app.ai.llm.fake import FakeLLM
from app.api.health import database_status
from app.events import EventPublisher, EventType, PublishError
from app.logging_config import JsonFormatter, configure_logging, request_id_var
from app.main import app
from app.pii import mask_pii

client = TestClient(app)


def sample(name: str, **labels: str) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


@pytest.fixture
def healthy_db():
    app.dependency_overrides[database_status] = lambda: True
    yield
    app.dependency_overrides.clear()


def test_metrics_endpoint_serves_prometheus_text(healthy_db) -> None:
    client.get("/health")

    response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "ticketsage_http_requests_total" in response.text
    assert "ticketsage_http_request_duration_seconds_bucket" in response.text


def test_requests_are_counted_by_route_template_not_raw_path(healthy_db) -> None:
    labels = {"method": "GET", "route": "/health", "status": "200"}
    before = sample("ticketsage_http_requests_total", **labels)

    client.get("/health")

    assert sample("ticketsage_http_requests_total", **labels) == before + 1


def test_unknown_paths_share_one_label() -> None:
    labels = {"method": "GET", "route": "unmatched", "status": "404"}
    before = sample("ticketsage_http_requests_total", **labels)

    client.get("/no-such-page/12345")

    assert sample("ticketsage_http_requests_total", **labels) == before + 1
    assert 'route="/no-such-page/12345"' not in client.get("/metrics").text


def test_every_response_carries_a_request_id(healthy_db) -> None:
    first = client.get("/health").headers["X-Request-ID"]
    second = client.get("/health").headers["X-Request-ID"]

    assert len(first) == 32 and first != second


def test_a_safe_incoming_request_id_is_kept(healthy_db) -> None:
    response = client.get("/health", headers={"X-Request-ID": "demo-run.42"})

    assert response.headers["X-Request-ID"] == "demo-run.42"


@pytest.mark.parametrize("bad", ["has spaces", "x" * 65, "new\nline", "<script>"])
def test_an_unsafe_incoming_request_id_is_replaced(healthy_db, bad: str) -> None:
    response = client.get("/health", headers={"X-Request-ID": bad})

    assert response.headers["X-Request-ID"] != bad
    assert len(response.headers["X-Request-ID"]) == 32


def test_each_request_is_logged_with_its_id_and_duration(
    healthy_db, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG, logger="app.request"):
        response = client.get("/health", headers={"X-Request-ID": "abc123"})

    [record] = [r for r in caplog.records if r.name == "app.request"]
    assert record.getMessage() == "GET /health 200"
    assert record.route == "/health" and record.status == 200
    assert record.duration_ms >= 0
    assert response.headers["X-Request-ID"] == "abc123"
    # The id is only set while the request runs.
    assert request_id_var.get() is None


def json_line(logger_name: str, message: str, **extra: object) -> dict:
    record = logging.getLogger(logger_name).makeRecord(
        logger_name, logging.INFO, __file__, 1, message, (), None, extra=extra
    )
    return json.loads(JsonFormatter().format(record))


def test_json_formatter_writes_one_object_with_extras() -> None:
    token = request_id_var.set("req-1")
    try:
        entry = json_line("app.test", "Handled ticket", ticket_id=7, outcome="ok")
    finally:
        request_id_var.reset(token)

    assert entry["level"] == "INFO"
    assert entry["logger"] == "app.test"
    assert entry["message"] == "Handled ticket"
    assert entry["request_id"] == "req-1"
    assert entry["ticket_id"] == 7 and entry["outcome"] == "ok"
    assert entry["ts"].endswith("Z")


def test_json_formatter_leaves_out_request_id_outside_requests() -> None:
    assert "request_id" not in json_line("app.workers.ai", "Worker started")


def test_json_formatter_includes_the_traceback() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        record = logging.getLogger("x").makeRecord(
            "x", logging.ERROR, __file__, 1, "failed", (), sys.exc_info()
        )

    entry = json.loads(JsonFormatter().format(record))

    assert "ValueError: boom" in entry["exc_info"]


def test_configure_logging_routes_uvicorn_through_one_json_handler(monkeypatch) -> None:
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    stream = io.StringIO()
    monkeypatch.setattr("sys.stdout", stream)
    try:
        configure_logging("info", "json")
        configure_logging("info", "json")  # idempotent: still one handler
        logging.getLogger("uvicorn.error").info("Started server process")

        assert len(root.handlers) == 1
        assert json.loads(stream.getvalue().strip())["logger"] == "uvicorn.error"
        assert logging.getLogger("uvicorn.access").level == logging.WARNING
    finally:
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)


TICKET = mask_pii(build_ticket_text("VPN down", "VPN says authentication failed", "incident"))
GOOD = json.dumps(
    {"category": "network", "priority": "high", "support_group": "Network Ops", "confidence": 0.9}
)


def test_llm_calls_are_counted_by_outcome() -> None:
    ok = sample("ticketsage_llm_calls_total", task="classify", outcome="ok")
    invalid = sample("ticketsage_llm_calls_total", task="classify", outcome="invalid_output")
    error = sample("ticketsage_llm_calls_total", task="classify", outcome="error")
    latencies = sample("ticketsage_llm_call_duration_seconds_count", task="classify")

    classify(TICKET, FakeLLM(["not json", GOOD]))
    classify(TICKET, FakeLLM([LLMError("timeout")]))

    assert sample("ticketsage_llm_calls_total", task="classify", outcome="ok") == ok + 1
    assert (
        sample("ticketsage_llm_calls_total", task="classify", outcome="invalid_output")
        == invalid + 1
    )
    assert sample("ticketsage_llm_calls_total", task="classify", outcome="error") == error + 1
    # Two answers came back (the invalid one and the good one); the error had none.
    assert sample("ticketsage_llm_call_duration_seconds_count", task="classify") == latencies + 2


class DownSQS:
    """An SQS client whose endpoint can't be reached."""

    def get_queue_url(self, QueueName: str) -> dict:  # noqa: N803 (boto3's name)
        return {"QueueUrl": f"http://sqs/{QueueName}"}

    def send_message(self, **_: object) -> dict:
        raise EndpointConnectionError(endpoint_url="http://sqs")


def test_failed_publishes_are_counted() -> None:
    labels = {"event_type": "TicketCreated", "outcome": "failed"}
    before = sample("ticketsage_events_published_total", **labels)
    publisher = EventPublisher(DownSQS(), "ticket-events", attempts=2, sleep=lambda _: None)

    with pytest.raises(PublishError):
        publisher.publish(EventType.TICKET_CREATED, {"ticket_id": 1})

    # Counted once per event, not once per attempt.
    assert sample("ticketsage_events_published_total", **labels) == before + 1
