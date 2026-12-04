import httpx
import pytest

from app.config import settings
from app.services.llm import LLMError, generate_json, strip_code_fences


def test_strip_code_fences():
    assert strip_code_fences('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert strip_code_fences('```\n[1, 2]\n```') == '[1, 2]'
    assert strip_code_fences('{"a": 1}') == '{"a": 1}'


def test_generate_json_retries_on_429_and_succeeds(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "llm_provider", "gemini")

    calls = 0
    sleeps: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"error": "rate limit"})
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": '```json\n{"cards": [1, 2]}\n```'}]
                        }
                    }
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = generate_json("make cards", client=client, sleep_fn=sleeps.append)

    assert result == {"cards": [1, 2]}
    assert calls == 2
    assert sleeps == [1]


def test_generate_json_falls_back_to_groq(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(settings, "groq_api_key", "fake-groq-key")
    monkeypatch.setattr(settings, "llm_provider", "gemini")

    hosts_hit: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts_hit.append(request.url.host)
        if "googleapis.com" in request.url.host:
            return httpx.Response(400, json={"error": "bad request"})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"ok": true}'}}]},
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = generate_json("ping", client=client, sleep_fn=lambda _: None)

    assert result == {"ok": True}
    assert hosts_hit == ["generativelanguage.googleapis.com", "api.groq.com"]


def test_generate_json_raises_on_invalid_json(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "llm_provider", "gemini")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "not json"}]}}]},
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(LLMError, match="valid JSON"):
            generate_json("bad", client=client, sleep_fn=lambda _: None)


def test_generate_json_falls_back_to_openrouter(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "openrouter_api_key", "fake-or-key")
    monkeypatch.setattr(settings, "llm_provider", "gemini")

    hosts_hit: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts_hit.append(request.url.host)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"provider": "openrouter"}'}}]},
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = generate_json("ping", client=client, sleep_fn=lambda _: None)

    assert result == {"provider": "openrouter"}
    assert hosts_hit == ["openrouter.ai"]
