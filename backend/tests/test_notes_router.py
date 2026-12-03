from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_db
from app.main import app
from app.routers.notes import extract_youtube_id
from app.schemas.notes import NoteChunkOut


def test_extract_youtube_id():
    assert extract_youtube_id("https://www.youtube.com/watch?v=aircAruvnKk") == "aircAruvnKk"
    assert extract_youtube_id("https://youtu.be/aircAruvnKk?t=10") == "aircAruvnKk"
    assert extract_youtube_id("https://example.com") is None


def test_notes_ask_formats_citations_and_calls_llm(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "test-key")
    app.dependency_overrides[get_db] = lambda: None

    fake_chunks = [
        NoteChunkOut(
            id=1,
            title="ml.pdf (p.4)",
            content="Gradient descent updates weights opposite the gradient.",
            source="ml.pdf",
            page=4,
            topic_id=None,
            score=0.91,
        )
    ]

    captured: dict = {}

    def fake_search(db, query, topic_id, limit):
        return fake_chunks

    def fake_chat(messages, **kwargs):
        captured["prompt"] = messages[0]["content"]
        captured["system"] = kwargs.get("system")
        return "Weights move opposite the gradient [ml.pdf p.4]."

    monkeypatch.setattr("app.routers.notes._search_chunks", fake_search)
    monkeypatch.setattr("app.routers.notes.llm_chat", fake_chat)

    try:
        client = TestClient(app)
        resp = client.post(
            "/notes/ask",
            headers={"X-API-Key": "test-key"},
            json={"question": "How does gradient descent update weights?"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["answer"] == "Weights move opposite the gradient [ml.pdf p.4]."
        assert len(body["citations"]) == 1
        assert body["citations"][0]["page"] == 4
        assert "[ml.pdf p.4]" in captured["prompt"]
    finally:
        app.dependency_overrides.clear()


def test_notes_upload_rejects_non_pdf(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "test-key")
    app.dependency_overrides[get_db] = lambda: None
    try:
        client = TestClient(app)
        resp = client.post(
            "/notes/upload",
            headers={"X-API-Key": "test-key"},
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert resp.status_code == 400
    finally:
        app.dependency_overrides.clear()
