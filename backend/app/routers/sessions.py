from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.db import get_db
from app.models.core import StudySession, Topic

router = APIRouter(
    prefix="/sessions",
    tags=["sessions"],
    dependencies=[Depends(verify_token)],
)


class SessionIn(BaseModel):
    topic_name: str = Field(min_length=1)
    domain: str = "college"
    minutes: int = Field(ge=1, le=600)
    reflection: str | None = None


class SessionOut(BaseModel):
    id: int
    topic_name: str
    minutes: int
    reflection: str | None = None
    created_at: datetime


class SessionStatsOut(BaseModel):
    days: int
    total_minutes: int
    sessions_count: int
    streak_days: int


def _get_or_create_topic(db: Session, name: str, domain: str) -> Topic:
    clean = name.strip()
    topic = db.scalar(select(Topic).where(Topic.name == clean, Topic.domain == domain))
    if topic is None:
        topic = Topic(name=clean, domain=domain)
        db.add(topic)
        db.flush()
    return topic


def compute_streak_days(dates: list[datetime], today: datetime | None = None) -> int:
    """Count consecutive days with activity ending today or yesterday."""
    if not dates:
        return 0
    ref = (today or datetime.now(timezone.utc)).date()
    active = {d.date() for d in dates}
    if ref not in active:
        ref = ref - timedelta(days=1)
    streak = 0
    while ref in active:
        streak += 1
        ref = ref - timedelta(days=1)
    return streak


@router.post("", response_model=SessionOut)
def log_study_session(
    payload: SessionIn,
    db: Session = Depends(get_db),
) -> SessionOut:
    """Record a study session for a topic."""
    topic = _get_or_create_topic(db, payload.topic_name, payload.domain)
    sess = StudySession(
        topic_id=topic.id,
        minutes=payload.minutes,
        reflection=payload.reflection,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return SessionOut(
        id=sess.id,
        topic_name=topic.name,
        minutes=sess.minutes,
        reflection=sess.reflection,
        created_at=sess.created_at,
    )


@router.get("/stats", response_model=SessionStatsOut)
def get_session_stats(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> SessionStatsOut:
    """Return total study minutes and current day streak."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.scalars(
        select(StudySession).where(StudySession.created_at >= cutoff)
    ).all()
    total_minutes = sum(r.minutes for r in rows)
    streak = compute_streak_days([r.created_at for r in rows])
    return SessionStatsOut(
        days=days,
        total_minutes=total_minutes,
        sessions_count=len(rows),
        streak_days=streak,
    )
