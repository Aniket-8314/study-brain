from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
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
    daily_minutes: int
    exam_dates: dict[str, str]
    weak_topics: list[WeakTopicSummary]
    today_plan: list[PlanBlockOut]


class PreferencesIn(BaseModel):
    daily_minutes: int = Field(ge=15, le=600)
    exam_dates: dict[str, str] = Field(default_factory=dict)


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
    mins_pref = db.get(Preference, "daily_minutes")
    daily_minutes = (
        int(mins_pref.value)
        if mins_pref and isinstance(mins_pref.value, int)
        else 90
    )
    exam_pref = db.get(Preference, "exam_dates")
    exam_dates = (
        {str(k): str(v) for k, v in exam_pref.value.items()}
        if exam_pref and isinstance(exam_pref.value, dict)
        else {}
    )

    weak = get_weak_topics(db, domain="cp", your_rating=rating, limit=5, now=now)
    plan = build_daily_plan(db, daily_minutes=daily_minutes, now=now)

    return DashboardOut(
        due_flashcards=due,
        streak_days=streak,
        cf_rating=rating,
        daily_minutes=daily_minutes,
        exam_dates=exam_dates,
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


@router.post("/preferences")
def update_preferences(
    payload: PreferencesIn,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Update daily_minutes and exam_dates used by the daily planner."""
    for key, val in (
        ("daily_minutes", payload.daily_minutes),
        ("exam_dates", payload.exam_dates),
    ):
        pref = db.get(Preference, key)
        if pref is None:
            db.add(Preference(key=key, value=val))
        else:
            pref.value = val
    db.commit()
    return {"daily_minutes": payload.daily_minutes, "exam_dates": payload.exam_dates}
