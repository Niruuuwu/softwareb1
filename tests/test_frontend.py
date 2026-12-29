from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_dashboard_serves_html_without_secrets() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Project Tracker & Knowledge Base" in response.text
    assert settings.api_key not in response.text
