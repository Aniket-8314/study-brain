from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Item, Preference, Review, StudySession, Topic
from app.routers.notes import _search_chunks
from app.routers.sessions import _get_or_create_topic, compute_streak_days
from app.services.codeforces import problem_url
from app.services.flashcards import generate_flashcards
from app.services.llm import chat as llm_chat
from app.services.recommender import recommend_next_problems
from app.services.weakness import get_weak_topics

TOOL_SPECS = [
    {
        "name": "get_weak_topics",
        "args": {"domain": "cp|ml|college|dev", "limit": "int (default 5)"},
        "purpose": "Rank weakest topics over the last 90 days.",
    },
    {
        "name": "recommend_problems",
        "args": {"count": "int (default 5)"},
        "purpose": "Recommend next unsolved Codeforces problems for weak topics.",
    },
    {
        "name": "get_due_flashcards",
        "args": {"limit": "int (default 10)"},
        "purpose": "List flashcards due for review right now.",
    },
    {
        "name": "make_flashcards",
        "args": {"text": "string", "count": "int (default 3)"},
        "purpose": "Generate and save new flashcards from text.",
    },
    {
        "name": "ask_notes",
        "args": {"question": "string"},
        "purpose": "Search uploaded PDF notes and answer with [file p.N] citations.",
    },
    {
        "name": "log_session",
        "args": {"topic": "string", "minutes": "int", "reflection": "string (optional)"},
        "purpose": "Record a completed study session.",
    },
    {
        "name": "schedule_review",
        "args": {"item_id": "int", "days": "int"},
        "purpose": "Manually reschedule a flashcard review N days from now.",
    },
    {
        "name": "get_study_stats",
        "args": {"days": "int (default 30)"},
        "purpose": "Return total study minutes, session count, and streak days.",
    },
    {
        "name": "save_preference",
        "args": {"key": "string", "value": "any JSON value"},
        "purpose": "Save a long-term user goal, daily_minutes, or exam_dates.",
    },
]


def execute_tool(db: Session, name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Execute one agent tool against the database and return a JSON-serializable dict."""
    try:
        if name == "get_weak_topics":
            domain = args.get("domain", "cp")
            limit = int(args.get("limit", 5))
            pref = db.get(Preference, "cf_rating")
            rating = int(pref.value) if pref and isinstance(pref.value, int) else 1200
            rows = get_weak_topics(db, domain=domain, your_rating=rating, limit=limit)
            return {
                "topics": [
                    {
                        "topic": r.topic_name,
                        "weakness": r.weakness,
                        "attempts": r.attempts,
                        "failures": r.failures,
                    }
                    for r in rows
                ]
            }

        if name == "recommend_problems":
            count = int(args.get("count", 5))
            pref = db.get(Preference, "cf_rating")
            rating = int(pref.value) if pref and isinstance(pref.value, int) else 1200
            recs = recommend_next_problems(db, your_rating=rating, limit=count)
            return {
                "problems": [
                    {
                        "id": it.id,
                        "title": it.title,
                        "rating": it.difficulty,
                        "topic": topic,
                        "url": problem_url(it.external_id or ""),
                    }
                    for it, _, topic in recs
                ]
            }

        if name == "get_due_flashcards":
            limit = int(args.get("limit", 10))
            now = datetime.now(timezone.utc)
            rows = db.execute(
                select(Item, Review)
                .join(Review, Review.item_id == Item.id)
                .where(Item.type == "flashcard", Review.due_at <= now)
                .order_by(Review.due_at.asc())
                .limit(limit)
            ).all()
            return {
                "due_count": len(rows),
                "cards": [{"id": it.id, "front": it.content} for it, _ in rows],
            }

        if name == "make_flashcards":
            text = str(args.get("text", "")).strip()
            count = int(args.get("count", 3))
            if not text:
                return {"error": "text is required"}
            created = generate_flashcards(db, text=text, count=count)
            return {
                "created": len(created),
                "cards": [
                    {"id": it.id, "front": it.content, "back": it.answer}
                    for it, _ in created
                ],
            }

        if name == "ask_notes":
            question = str(args.get("question", "")).strip()
            if not question:
                return {"error": "question is required"}
            chunks = _search_chunks(db, question, None, 5)
            if not chunks:
                return {"answer": "No matching notes uploaded yet.", "citations": []}
            ctx = "\n\n".join(
                f"[{c.source or 'note'} p.{c.page or '?'}]\n{c.content}" for c in chunks
            )
            ans = llm_chat(
                [{"role": "user", "content": f"Context:\n{ctx}\n\nQuestion: {question}"}],
                system="Answer ONLY from the context and cite [filename p.N]. Format math in LaTeX $...$.",
                temperature=0.1,
            )
            return {
                "answer": ans,
                "citations": [f"{c.source} p.{c.page}" for c in chunks],
            }

        if name == "log_session":
            topic_name = str(args.get("topic", "General")).strip()
            minutes = int(args.get("minutes", 25))
            reflection = args.get("reflection")
            topic = _get_or_create_topic(db, topic_name, "college")
            sess = StudySession(
                topic_id=topic.id,
                minutes=minutes,
                reflection=str(reflection) if reflection else None,
            )
            db.add(sess)
            db.commit()
            return {"logged": True, "topic": topic.name, "minutes": minutes}

        if name == "schedule_review":
            item_id = int(args["item_id"])
            days = int(args["days"])
            rev = db.get(Review, item_id)
            if rev is None:
                return {"error": f"Review {item_id} not found"}
            rev.due_at = datetime.now(timezone.utc) + timedelta(days=days)
            rev.interval_days = days
            db.commit()
            return {"scheduled": True, "item_id": item_id, "days": days}

        if name == "get_study_stats":
            days = int(args.get("days", 30))
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            rows = db.scalars(
                select(StudySession).where(StudySession.created_at >= cutoff)
            ).all()
            return {
                "days": days,
                "total_minutes": sum(r.minutes for r in rows),
                "sessions": len(rows),
                "streak_days": compute_streak_days([r.created_at for r in rows]),
            }

        if name == "save_preference":
            key = str(args.get("key", "")).strip()
            if not key:
                return {"error": "key is required"}
            value = args.get("value")
            pref = db.get(Preference, key)
            if pref is None:
                db.add(Preference(key=key, value=value))
            else:
                pref.value = value
            db.commit()
            return {"saved": True, "key": key, "value": value}

        return {"error": f"Unknown tool: {name}"}
    except Exception as exc:
        return {"error": str(exc)}
