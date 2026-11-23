"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Looks for .env in backend/ and in the repo root, so `uvicorn` works from either.
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "TicketSage"
    app_env: str = "development"
    log_level: str = "info"
    database_url: str = "postgresql+psycopg://ticketsage:ticketsage@localhost:5432/ticketsage"
    cors_origins: str = "http://localhost:5173"
    jwt_secret: str = "change-me"
    jwt_expires_minutes: int = 60

    # Knowledge base / RAG
    embedding_model: str = "all-MiniLM-L6-v2"
    # Folder with the KB markdown files. Empty means the repo's kb/ folder.
    kb_dir: str = ""

    # Events / SQS (see docs/events.md). Empty endpoint means real AWS SQS.
    aws_region: str = "us-west-2"
    sqs_queue_name: str = "ticket-events"
    sqs_endpoint_url: str = ""
    # Only needed for LocalStack ("test"/"test"). Leave empty on AWS to use the IAM role.
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    # Attempts per publish (1 try + retries) and the first backoff delay in seconds.
    event_publish_attempts: int = 3
    event_publish_backoff_seconds: float = 0.2
    # Notification worker: seconds each SQS long poll waits for messages (max 20).
    notification_wait_seconds: int = 20

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
