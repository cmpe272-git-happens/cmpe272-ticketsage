"""Prometheus metrics for the API and the workers (issue #43).

The API serves them at ``GET /metrics``. Each worker serves its own on
``WORKER_METRICS_PORT`` when that is set, because workers are separate processes.

Labels are kept to small, fixed sets (route templates, event types, outcomes) so the
number of time series stays bounded. Never put ticket ids, user ids or text in a label.
"""

from prometheus_client import Counter, Histogram, start_http_server

# Request latencies in seconds; the API's slow paths (RAG, embeddings) take 1 to 5 s.
_LATENCY_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
# LLM calls take much longer than requests.
_LLM_BUCKETS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 15.0, 30.0, 60.0)

HTTP_REQUESTS = Counter(
    "ticketsage_http_requests_total",
    "HTTP requests handled by the API.",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "ticketsage_http_request_duration_seconds",
    "Time the API took to answer a request.",
    ["method", "route"],
    buckets=_LATENCY_BUCKETS,
)
TICKETS_CREATED = Counter(
    "ticketsage_tickets_created_total",
    "Tickets created through the API.",
    ["type"],
)
EVENTS_PUBLISHED = Counter(
    "ticketsage_events_published_total",
    "Ticket events sent to SNS/SQS, by outcome (sent, or failed after all retries).",
    ["event_type", "outcome"],
)
LLM_CALLS = Counter(
    "ticketsage_llm_calls_total",
    "LLM calls by task (classify, rag) and outcome (ok, invalid_output, error).",
    ["task", "outcome"],
)
LLM_LATENCY = Histogram(
    "ticketsage_llm_call_duration_seconds",
    "Time one LLM call took, as reported by the provider adapter.",
    ["task"],
    buckets=_LLM_BUCKETS,
)
LLM_TOKENS = Counter(
    "ticketsage_llm_tokens_total",
    "Tokens sent to (input) and received from (output) the LLM.",
    ["task", "direction"],
)
WORKER_MESSAGES = Counter(
    "ticketsage_worker_messages_total",
    "Queue messages a worker processed, by outcome (handled, or failed and left for retry).",
    ["worker", "outcome"],
)


def observe_llm_response(task: str, latency_ms: float, input_tokens: int, output_tokens: int):
    """Record the latency and tokens of one LLM answer (the outcome is counted separately)."""
    LLM_LATENCY.labels(task).observe(latency_ms / 1000)
    LLM_TOKENS.labels(task, "input").inc(input_tokens)
    LLM_TOKENS.labels(task, "output").inc(output_tokens)


def start_worker_metrics_server(port: int) -> bool:
    """Serve this process's metrics on ``port`` for Prometheus. 0 turns it off."""
    if port <= 0:
        return False
    start_http_server(port)
    return True
