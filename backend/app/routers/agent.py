from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.runner import run_agent
from app.core.security import verify_token
from app.db import get_db
from app.models.core import ChatMessage

router = APIRouter(
    prefix="/agent",
    tags=["agent"],
    dependencies=[Depends(verify_token)],
)


class AgentChatIn(BaseModel):
    message: str = Field(min_length=1)


class AgentChatOut(BaseModel):
    answer: str
    tool_calls: list[dict[str, Any]]


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    tool_calls: list[dict[str, Any]] | None = None
    created_at: datetime


@router.post("/chat", response_model=AgentChatOut)
def chat_with_agent(
    payload: AgentChatIn,
    db: Session = Depends(get_db),
) -> AgentChatOut:
    """Send a message to the study/CP agent and return its reply + tool calls."""
    answer, trace = run_agent(db, payload.message.strip())
    return AgentChatOut(answer=answer, tool_calls=trace)


@router.get("/history", response_model=list[ChatMessageOut])
def get_chat_history(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[ChatMessageOut]:
    """Return recent persisted chat messages."""
    rows = list(
        db.scalars(
            select(ChatMessage).order_by(ChatMessage.id.desc()).limit(limit)
        ).all()
    )
    rows.reverse()
    return [
        ChatMessageOut(
            id=r.id,
            role=r.role,
            content=r.content,
            tool_calls=r.tool_calls if isinstance(r.tool_calls, list) else None,
            created_at=r.created_at,
        )
        for r in rows
    ]
