from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.db import get_db
from app.models.core import Attempt, Item, Preference, Review, StudySession
from app.routers.sessions import compute_streak_days
from app.services.planner import build_daily_plan
from app.services.weakness import get_weak_topics

router = APIRouter(
    prefix="/dashboard",
    tags=["dashboard"],
    dependencies=[Depends(verify_token)],
)


class PlanBlockOut(BaseModel):
    kind: str
    title: str
    minutes: int
    detail: str


class WeakTopicSummary(BaseModel):
    topic_name: str
    weakness: float
    attempts: int


class DashboardOut(BaseModel):
    due_flashcards: int
    streak_days: int
    cf_rating: int
    weak_topics: list[WeakTopicSummary]
    today_plan: list[PlanBlockOut]


@router.get("", response_model=DashboardOut)
def get_dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    """Aggregate today's due flashcards, study streak, weak topics, and daily plan."""
    now = datetime.now(timezone.utc)
    due = (
        db.scalar(
            select(func.count(Review.item_id))
            .join(Item, Item.id == Review.item_id)
            .where(Item.type == "flashcard", Review.due_at <= now)
        )
        or 0
    )

    attempt_dates = list(db.scalars(select(Attempt.created_at)).all())
    session_dates = list(db.scalars(select(StudySession.created_at)).all())
    streak = compute_streak_days(attempt_dates + session_dates, today=now)

    rating_pref = db.get(Preference, "cf_rating")
    rating = (
        int(rating_pref.value)
        if rating_pref and isinstance(rating_pref.value, int)
        else 1200
    )

    weak = get_weak_topics(db, domain="cp", your_rating=rating, limit=5, now=now)
    plan = build_daily_plan(db, now=now)

    return DashboardOut(
        due_flashcards=due,
        streak_days=streak,
        cf_rating=rating,
        weak_topics=[
            WeakTopicSummary(
                topic_name=w.topic_name, weakness=w.weakness, attempts=w.attempts
            )
            for w in weak
        ],
        today_plan=[
            PlanBlockOut(
                kind=b.kind, title=b.title, minutes=b.minutes, detail=b.detail
            )
            for b in plan
        ],
    )
