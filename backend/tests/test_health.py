from fastapi.testclient import TestClient

from app.api.health import database_status
from app.main import app

client = TestClient(app)


def test_health_ok_when_database_reachable():
    app.dependency_overrides[database_status] = lambda: True
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_degraded_when_database_down():
    app.dependency_overrides[database_status] = lambda: False
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unreachable"}
