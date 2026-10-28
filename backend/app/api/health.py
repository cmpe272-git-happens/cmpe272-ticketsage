"""Health check used by Docker Compose, CI and the AWS deploy."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.db import check_database

router = APIRouter(tags=["health"])


def database_status() -> bool:
    return check_database()


@router.get("/health")
def health(response: Response, db_ok: Annotated[bool, Depends(database_status)]) -> dict:
    """Report whether the API is up and can reach the database."""
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "unreachable"}
