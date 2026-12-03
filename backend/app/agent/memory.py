from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import ChatMessage, Preference


def load_recent_messages(db: Session, limit: int = 16) -> list[dict[str, str]]:
    """Return the last `limit` chat turns in chronological order."""
    rows = list(
        db.scalars(
            select(ChatMessage).order_by(ChatMessage.id.desc()).limit(limit)
        ).all()
    )
    rows.reverse()
    return [{"role": r.role, "content": r.content} for r in rows]


def append_message(
    db: Session,
    *,
    role: str,
    content: str,
    tool_calls: list[dict[str, Any]] | None = None,
) -> ChatMessage:
    msg = ChatMessage(role=role, content=content, tool_calls=tool_calls)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def load_preferences(db: Session) -> dict[str, Any]:
    return {p.key: p.value for p in db.scalars(select(Preference)).all()}
