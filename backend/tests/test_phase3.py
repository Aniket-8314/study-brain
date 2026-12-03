from datetime import datetime, timedelta, timezone
import json

from app.agent.runner import run_agent
from app.routers.sessions import compute_streak_days


def test_compute_streak_days():
    now = datetime(2026, 5, 10, 14, 0, tzinfo=timezone.utc)
    dates = [
        now,
        now - timedelta(days=1),
        now - timedelta(days=2),
        now - timedelta(days=5),
    ]
    assert compute_streak_days(dates, today=now) == 3
    assert compute_streak_days([], today=now) == 0


def test_run_agent_executes_tool_then_returns_answer(monkeypatch):
    monkeypatch.setattr("app.agent.runner.load_preferences", lambda db: {"daily_minutes": 90})
    monkeypatch.setattr("app.agent.runner.load_recent_messages", lambda db, limit=14: [])
    saved: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.agent.runner.append_message",
        lambda db, *, role, content, tool_calls=None: saved.append((role, content)),
    )
    monkeypatch.setattr(
        "app.agent.runner.execute_tool",
        lambda db, name, args: {"topics": [{"topic": "dp", "weakness": 0.81}]},
    )

    replies = iter(
        [
            json.dumps({"tool": "get_weak_topics", "args": {"domain": "cp", "limit": 3}}),
            json.dumps({"answer": "Your weakest topic is **dp** (0.81)."}),
        ]
    )
    answer, trace = run_agent(
        None,  # type: ignore[arg-type]
        "What should I practice?",
        chat_fn=lambda *a, **kw: next(replies),
    )

    assert answer == "Your weakest topic is **dp** (0.81)."
    assert len(trace) == 1
    assert trace[0]["tool"] == "get_weak_topics"
    assert saved[0][0] == "user"
    assert saved[1][0] == "assistant"


def test_run_agent_caps_iterations(monkeypatch):
    monkeypatch.setattr("app.agent.runner.load_preferences", lambda db: {})
    monkeypatch.setattr("app.agent.runner.load_recent_messages", lambda db, limit=14: [])
    monkeypatch.setattr("app.agent.runner.append_message", lambda *a, **kw: None)
    monkeypatch.setattr("app.agent.runner.execute_tool", lambda db, n, a: {"ok": True})

    answer, trace = run_agent(
        None,  # type: ignore[arg-type]
        "loop forever",
        max_iterations=3,
        chat_fn=lambda *a, **kw: json.dumps({"tool": "get_study_stats", "args": {}}),
    )
    assert len(trace) == 3
    assert "maximum tool steps" in answer
