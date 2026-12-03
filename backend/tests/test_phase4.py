from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_db
from app.main import app
from app.schemas.notes import NoteChunkOut


def test_stress_test_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "test-key")
    monkeypatch.setattr(
        "app.routers.cp.generate_json",
        lambda prompt, system=None: {
            "generator_code": "import random\nprint(random.randint(1, 10))",
            "instructions": "Run brute vs optimal in a loop.",
        },
    )
    client = TestClient(app)
    resp = client.post(
        "/cp/stress-test",
        headers={"X-API-Key": "test-key"},
        json={"problem_summary": "Find max subarray sum", "language": "cpp"},
    )
    assert resp.status_code == 200
    assert "random.randint" in resp.json()["generator_code"]


def test_feynman_tutor_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "test-key")
    app.dependency_overrides[get_db] = lambda: None
    monkeypatch.setattr(
        "app.routers.agent._search_chunks",
        lambda db, q, tid, k: [
            NoteChunkOut(
                id=1,
                title="ml.pdf (p.2)",
                content="PCA projects data onto orthogonal principal components.",
                source="ml.pdf",
                page=2,
            )
        ],
    )
    monkeypatch.setattr(
        "app.routers.agent.llm_chat",
        lambda msgs, **kw: "Good intuition! What role does the covariance matrix play?",
    )
    try:
        client = TestClient(app)
        resp = client.post(
            "/agent/feynman",
            headers={"X-API-Key": "test-key"},
            json={
                "concept": "PCA",
                "explanation": "PCA reduces dimensions by finding directions of max variance.",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "covariance" in body["feedback"]
        assert body["citations"] == ["ml.pdf p.2"]
    finally:
        app.dependency_overrides.clear()
