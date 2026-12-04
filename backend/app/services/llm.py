import json
import re
import time
from typing import Any

import httpx

from app.config import settings

_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL)


class LLMError(RuntimeError):
    """Raised when all configured LLM providers fail."""


def strip_code_fences(text: str) -> str:
    """Remove surrounding markdown code fences from an LLM response."""
    cleaned = text.strip()
    match = _FENCE_RE.match(cleaned)
    return match.group(1).strip() if match else cleaned


def _call_gemini(
    client: httpx.Client,
    messages: list[dict[str, str]],
    system: str | None,
    temperature: float,
    json_mode: bool,
) -> str:
    if not settings.gemini_api_key:
        raise LLMError("GEMINI_API_KEY is not configured")

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    contents = [
        {
            "role": "model" if m["role"] == "assistant" else "user",
            "parts": [{"text": m["content"]}],
        }
        for m in messages
    ]
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {"temperature": temperature},
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}

    resp = client.post(url, params={"key": settings.gemini_api_key}, json=payload)
    resp.raise_for_status()
    data = resp.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected Gemini response shape: {data}") from exc


def _call_groq(
    client: httpx.Client,
    messages: list[dict[str, str]],
    system: str | None,
    temperature: float,
    json_mode: bool,
) -> str:
    if not settings.groq_api_key:
        raise LLMError("GROQ_API_KEY is not configured")

    full_messages: list[dict[str, str]] = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)

    payload: dict[str, Any] = {
        "model": settings.groq_model,
        "messages": full_messages,
        "temperature": temperature,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    resp = client.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
        json=payload,
    )
    resp.raise_for_status()
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected Groq response shape: {data}") from exc


def _call_openrouter(
    client: httpx.Client,
    messages: list[dict[str, str]],
    system: str | None,
    temperature: float,
    json_mode: bool,
) -> str:
    if not settings.openrouter_api_key:
        raise LLMError("OPENROUTER_API_KEY is not configured")

    full_messages: list[dict[str, str]] = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)

    payload: dict[str, Any] = {
        "model": settings.openrouter_model,
        "messages": full_messages,
        "temperature": temperature,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    resp = client.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
        json=payload,
    )
    resp.raise_for_status()
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected OpenRouter response shape: {data}") from exc


_PROVIDERS = {
    "gemini": _call_gemini,
    "groq": _call_groq,
    "openrouter": _call_openrouter,
}


def _provider_order(primary: str | None = None) -> list[str]:
    first = (primary or settings.llm_provider).lower()
    order = [first] if first in _PROVIDERS else []
    for name in _PROVIDERS:
        if name not in order:
            order.append(name)
    return order


def chat(
    messages: list[dict[str, str]],
    *,
    system: str | None = None,
    temperature: float = 0.2,
    json_mode: bool = False,
    max_retries: int = 3,
    client: httpx.Client | None = None,
    sleep_fn: Any = time.sleep,
) -> str:
    """Send a chat completion request with 429/5xx retry and provider fallback."""
    own_client = client is None
    http = client or httpx.Client(timeout=30.0)
    errors: list[str] = []

    try:
        for provider in _provider_order():
            caller = _PROVIDERS[provider]
            for attempt in range(max_retries):
                try:
                    return caller(http, messages, system, temperature, json_mode)
                except httpx.HTTPStatusError as exc:
                    code = exc.response.status_code
                    errors.append(f"{provider} HTTP {code}")
                    if code in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
                        sleep_fn(2**attempt)
                        continue
                    break
                except (httpx.RequestError, LLMError) as exc:
                    errors.append(f"{provider}: {exc}")
                    break
        raise LLMError("All LLM providers failed: " + "; ".join(errors))
    finally:
        if own_client:
            http.close()


def generate_json(
    prompt: str,
    *,
    system: str | None = None,
    temperature: float = 0.1,
    client: httpx.Client | None = None,
    sleep_fn: Any = time.sleep,
) -> Any:
    """Prompt the LLM for JSON, strip code fences, and parse the result."""
    sys_msg = (
        f"{system}\nReturn ONLY valid JSON."
        if system
        else "Return ONLY valid JSON."
    )
    raw = chat(
        [{"role": "user", "content": prompt}],
        system=sys_msg,
        temperature=temperature,
        json_mode=True,
        client=client,
        sleep_fn=sleep_fn,
    )
    cleaned = strip_code_fences(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMError(f"Model did not return valid JSON: {cleaned[:200]}") from exc
