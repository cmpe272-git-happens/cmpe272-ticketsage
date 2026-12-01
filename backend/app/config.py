"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Looks for .env in backend/ and in the repo root, so `uvicorn` works from either.
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "TicketSage"
    app_env: str = "development"
    log_level: str = "info"
    # json (one JSON object per line, see app/logging_config.py) or text.
    log_format: str = "json"
    database_url: str = "postgresql+psycopg://ticketsage:ticketsage@localhost:5432/ticketsage"
    cors_origins: str = "http://localhost:5173"
    jwt_secret: str = "change-me"
    jwt_expires_minutes: int = 60
    camunda_url: str = "http://camunda:8080/engine-rest"
    camunda_process_key: str = "ticketsageApproval"
    camunda_worker_id: str = "ticketsage-worker"

    # Knowledge base / RAG
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    # Exact model version (Hugging Face commit), so every run uses identical weights.
    # Changing the model or revision re-embeds every document on the next ingest.
    embedding_model_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    # Folder with the KB markdown files. Empty means the repo's kb/ folder.
    kb_dir: str = ""

    # LLM (see app/ai/llm). "fake" needs no key and makes no network calls (tests, CI).
    llm_provider: str = "fake"  # fake | openai | anthropic
    # Models for classification and RAG answers; empty means the provider's default
    # (app/ai/llm/factory.py).
    llm_model_classify: str = ""
    llm_model_rag: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    # Per request. The SDK retries network errors, 429 and 5xx this many times with backoff.
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    llm_max_output_tokens: int = 2048
    # Self-service (POST /kb/suggest) gives up after this many seconds in total, retries
    # included, and returns no answer (timed_out). The AI worker keeps the settings above.
    self_service_timeout_seconds: float = 60.0

    # Events / SQS (see docs/events.md). Empty endpoint means real AWS SQS.
    aws_region: str = "us-west-2"
    sqs_queue_name: str = "ticket-events"
    # Queue the AI worker reads: TicketCreated and TicketResolved from the SNS topic.
    sqs_ai_queue_name: str = "ai-events"
    sqs_endpoint_url: str = ""
    # SNS topic that fans events out to every worker's queue (docs/events.md). Empty: send
    # straight to the sqs_queue_name queue (no fan-out).
    sns_topic_arn: str = ""
    # Only needed for LocalStack ("test"/"test"). Leave empty on AWS to use the IAM role.
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    # Attempts per publish (1 try + retries) and the first backoff delay in seconds.
    event_publish_attempts: int = 3
    event_publish_backoff_seconds: float = 0.2
    # Notification worker: seconds each SQS long poll waits for messages (max 20).
    notification_wait_seconds: int = 20
    ai_worker_wait_seconds: int = 20
    # Port a worker serves its Prometheus metrics on (app/metrics.py). 0 turns it off.
    worker_metrics_port: int = 0
    # How often the AI worker looks for recent tickets with no suggestion (safety net).
    ai_worker_sweep_seconds: float = 60.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
