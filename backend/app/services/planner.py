from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.core import Item, Preference, Review, StudySession, Topic
from app.services.recommender import recommend_next_problems
from app.services.weakness import get_weak_topics


@dataclass(frozen=True)
class PlanBlock:
    kind: str  # "flashcards" | "cp" | "study"
    title: str
    minutes: int
    detail: str


def build_daily_plan(
    db: Session,
    *,
    daily_minutes: int | None = None,
    now: datetime | None = None,
) -> list[PlanBlock]:
    """Build a deterministic daily study plan (zero LLM quota)."""
    ref_now = now or datetime.now(timezone.utc)

    if daily_minutes is None:
        pref = db.get(Preference, "daily_minutes")
        daily_minutes = int(pref.value) if pref and isinstance(pref.value, int) else 90

    remaining = max(15, daily_minutes)
    blocks: list[PlanBlock] = []

    # 1. Due flashcards first (~10 minutes)
    due_count = (
        db.scalar(
            select(func.count(Review.item_id))
            .join(Item, Item.id == Review.item_id)
            .where(Item.type == "flashcard", Review.due_at <= ref_now)
        )
        or 0
    )
    if due_count > 0:
        fc_mins = min(15, max(5, due_count * 2), remaining)
        blocks.append(
            PlanBlock(
                kind="flashcards",
                title=f"Review {due_count} due flashcard(s)",
                minutes=fc_mins,
                detail="Keep your SM-2 retention streak alive.",
            )
        )
        remaining -= fc_mins

    # 2. 1-2 weak-topic CP problems
    rating_pref = db.get(Preference, "cf_rating")
    rating = (
        int(rating_pref.value)
        if rating_pref and isinstance(rating_pref.value, int)
        else 1200
    )
    if remaining >= 25:
        recs = recommend_next_problems(db, your_rating=rating, limit=2)
        cp_mins = min(45, remaining)
        if recs:
            titles = ", ".join(it.external_id or it.title or "problem" for it, _, _ in recs)
            topics = ", ".join({t for _, _, t in recs})
            blocks.append(
                PlanBlock(
                    kind="cp",
                    title=f"Solve 1-2 CP problems ({topics})",
                    minutes=cp_mins,
                    detail=f"Suggested: {titles}",
                )
            )
        else:
            weak = get_weak_topics(db, domain="cp", your_rating=rating, limit=2)
            focus = ", ".join(w.topic_name for w in weak) if weak else "CP practice"
            blocks.append(
                PlanBlock(
                    kind="cp",
                    title=f"CP practice ({focus})",
                    minutes=cp_mins,
                    detail="Sync Codeforces problemset for tailored recommendations.",
                )
            )
        remaining -= cp_mins

    # 3. Remaining time -> college / ML topic with nearest exam or least-recent session
    if remaining > 0:
        exam_pref = db.get(Preference, "exam_dates")
        exam_dates = exam_pref.value if exam_pref and isinstance(exam_pref.value, dict) else {}
        chosen_topic = None
        chosen_reason = "Least recently studied ML/college topic."

        if exam_dates:
            # Pick nearest future exam date
            upcoming = sorted(exam_dates.items(), key=lambda kv: str(kv[1]))
            chosen_topic = upcoming[0][0]
            chosen_reason = f"Upcoming exam on {upcoming[0][1]}."
        else:
            row = db.execute(
                select(Topic.name, func.max(StudySession.created_at).label("last_at"))
                .outerjoin(StudySession, StudySession.topic_id == Topic.id)
                .where(Topic.domain.in_(["ml", "college"]))
                .group_by(Topic.id, Topic.name)
                .order_by(func.max(StudySession.created_at).asc().nullsfirst())
                .limit(1)
            ).first()
            if row:
                chosen_topic = row[0]

        blocks.append(
            PlanBlock(
                kind="study",
                title=f"Deep study: {chosen_topic or 'ML / College Notes'}",
                minutes=remaining,
                detail=chosen_reason,
            )
        )

    return blocks
