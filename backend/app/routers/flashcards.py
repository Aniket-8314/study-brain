from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.db import get_db
from app.models.core import Attempt, Item, Review
from app.schemas.flashcards import (
    FlashcardGenerateIn,
    FlashcardGradeIn,
    FlashcardGradeOut,
    FlashcardOut,
)
from app.services.flashcards import generate_flashcards
from app.services.sm2 import next_due_at, sm2

router = APIRouter(
    prefix="/flashcards",
    tags=["flashcards"],
    dependencies=[Depends(verify_token)],
)


def _to_out(item: Item, review: Review) -> FlashcardOut:
    return FlashcardOut(
        id=item.id,
        front=item.content,
        back=item.answer or "",
        topic_id=item.topic_id,
        ease=review.ease,
        interval_days=review.interval_days,
        repetitions=review.repetitions,
        due_at=review.due_at,
    )


@router.post("/generate", response_model=list[FlashcardOut])
def create_flashcards(
    payload: FlashcardGenerateIn,
    db: Session = Depends(get_db),
) -> list[FlashcardOut]:
    """Generate flashcards from a note chunk (cached) or raw text."""
    text = payload.text
    topic_id = payload.topic_id

    if payload.item_id is not None:
        chunk = db.get(Item, payload.item_id)
        if chunk is None:
            raise HTTPException(status_code=404, detail="Source item not found")
        text = chunk.content
        topic_id = topic_id if topic_id is not None else chunk.topic_id

    if not text or not text.strip():
        raise HTTPException(
            status_code=400, detail="Provide either item_id or non-empty text"
        )

    rows = generate_flashcards(
        db,
        text=text,
        topic_id=topic_id,
        chunk_item_id=payload.item_id,
        count=payload.count,
    )
    return [_to_out(item, review) for item, review in rows]


@router.get("/due", response_model=list[FlashcardOut])
def get_due_flashcards(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[FlashcardOut]:
    """Return flashcards whose review due_at is at or before now."""
    now = datetime.now(timezone.utc)
    rows = db.execute(
        select(Item, Review)
        .join(Review, Review.item_id == Item.id)
        .where(Item.type == "flashcard", Review.due_at <= now)
        .order_by(Review.due_at.asc())
        .limit(limit)
    ).all()
    return [_to_out(item, review) for item, review in rows]


@router.post("/{item_id}/grade", response_model=FlashcardGradeOut)
def grade_flashcard(
    item_id: int,
    payload: FlashcardGradeIn,
    db: Session = Depends(get_db),
) -> FlashcardGradeOut:
    """Grade a flashcard review (0-5) and update its SM-2 schedule."""
    review = db.get(Review, item_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Flashcard review not found")

    ease, interval, reps = sm2(
        review.ease, review.interval_days, review.repetitions, payload.quality
    )
    due = next_due_at(interval)

    review.ease = ease
    review.interval_days = interval
    review.repetitions = reps
    review.due_at = due

    db.add(
        Attempt(
            item_id=item_id,
            verdict="correct" if payload.quality >= 3 else "wrong",
            quality=payload.quality,
        )
    )
    db.commit()
    db.refresh(review)

    return FlashcardGradeOut(
        item_id=item_id,
        ease=review.ease,
        interval_days=review.interval_days,
        repetitions=review.repetitions,
        due_at=review.due_at,
    )
