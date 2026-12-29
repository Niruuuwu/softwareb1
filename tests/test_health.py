from fastapi.testclient import TestClient

from app import main as main_module
from app.main import app

client = TestClient(app)


def test_health_returns_ok(monkeypatch) -> None:
    async def fake_ok() -> bool:
        return True

    monkeypatch.setattr(main_module, "check_db_health", fake_ok)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_returns_503_when_db_down(monkeypatch) -> None:
    async def fake_down() -> bool:
        return False

    monkeypatch.setattr(main_module, "check_db_health", fake_down)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unavailable"}


def test_health_rejects_post() -> None:
    response = client.post("/health")
    assert response.status_code == 405
