from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth import require_api_key
from app.config import settings

_test_app = FastAPI()


@_test_app.get("/protected", dependencies=[Depends(require_api_key)])
async def protected_route() -> dict[str, str]:
    return {"ok": "yes"}


client = TestClient(_test_app)


def test_missing_token_returns_401() -> None:
    response = client.get("/protected")
    assert response.status_code == 401


def test_wrong_token_returns_401() -> None:
    response = client.get("/protected", headers={"Authorization": "Bearer wrong-key"})
    assert response.status_code == 401


def test_valid_token_returns_200() -> None:
    response = client.get("/protected", headers={"Authorization": f"Bearer {settings.api_key}"})
    assert response.status_code == 200
    assert response.json() == {"ok": "yes"}
