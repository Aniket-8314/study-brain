from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.config import settings
from app.core.security import verify_token

_app = FastAPI()


@_app.get("/protected")
def protected(_: str = Depends(verify_token)):
    return {"ok": True}


def test_verify_token_accepts_x_api_key_and_bearer(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "secret-123")
    client = TestClient(_app)

    assert client.get("/protected").status_code == 401
    assert client.get("/protected", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/protected", headers={"X-API-Key": "secret-123"}).status_code == 200
    assert (
        client.get("/protected", headers={"Authorization": "Bearer secret-123"}).status_code
        == 200
    )
