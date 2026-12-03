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
from app.routers.notes import _search_chunks
from app.services.llm import chat as llm_chat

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


class FeynmanIn(BaseModel):
    concept: str = Field(min_length=2)
    explanation: str = Field(min_length=5)


class FeynmanOut(BaseModel):
    feedback: str
    citations: list[str]


@router.post("/feynman", response_model=FeynmanOut)
def feynman_tutor(
    payload: FeynmanIn,
    db: Session = Depends(get_db),
) -> FeynmanOut:
    """Evaluate a user's Feynman-technique explanation against uploaded notes."""
    chunks = _search_chunks(db, payload.concept, None, 4)
    ctx = "\n\n".join(
        f"[{c.source or 'note'} p.{c.page or '?'}]\n{c.content}" for c in chunks
    )
    system = (
        "You are a Feynman-technique tutor. Compare the student's explanation against the reference notes (if provided). "
        "1) Highlight what they explained accurately, 2) point out any gaps or misconceptions clearly, "
        "3) ask ONE targeted follow-up question to test deeper understanding. Format math in $...$ LaTeX."
    )
    prompt = (
        f"Concept: {payload.concept}\n\n"
        f"Reference Notes:\n{ctx or '(No uploaded notes matched; evaluate from first principles.)'}\n\n"
        f"Student Explanation:\n{payload.explanation}"
    )
    feedback = llm_chat(
        [{"role": "user", "content": prompt}], system=system, temperature=0.2
    )
    citations = [f"{c.source or 'note'} p.{c.page or '?'}" for c in chunks]
    return FeynmanOut(feedback=feedback, citations=citations)
