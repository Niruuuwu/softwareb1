from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_request_logging_does_not_leak_secrets(capsys) -> None:
    resp = client.get("/projects", headers={"Authorization": f"Bearer {settings.api_key}"})
    assert resp.status_code == 200
    captured = capsys.readouterr().out
    assert "request_completed" in captured
    assert "/projects" in captured
    assert settings.api_key not in captured
