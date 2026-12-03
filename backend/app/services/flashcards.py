from typing import Any, Callable

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Item, Review
from app.services.llm import LLMError, generate_json


class FlashcardPair(BaseModel):
    front: str = Field(min_length=1)
    back: str = Field(min_length=1)


_SYSTEM_PROMPT = (
    "You are creating spaced-repetition flashcards from study material. "
    'Return ONLY JSON in the shape {"cards": [{"front": "...", "back": "..."}]}. '
    "Rules: one concise fact per card, no yes/no questions, clear self-contained prompts, "
    "and format any math in valid LaTeX ($...$)."
)


def _parse_cards(raw: Any) -> list[FlashcardPair]:
    items = raw.get("cards") if isinstance(raw, dict) else raw
    if not isinstance(items, list) or not items:
        raise LLMError(f"Expected non-empty cards list, got: {raw}")
    return [FlashcardPair.model_validate(card) for card in items]


def generate_flashcards(
    db: Session,
    *,
    text: str,
    topic_id: int | None = None,
    chunk_item_id: int | None = None,
    count: int = 4,
    llm_json_fn: Callable[..., Any] = generate_json,
) -> list[tuple[Item, Review]]:
    """Generate flashcards from text (cached by chunk_item_id) and create Review rows."""
    if chunk_item_id is not None:
        cached_rows = db.execute(
            select(Item, Review)
            .join(Review, Review.item_id == Item.id)
            .where(
                Item.type == "flashcard",
                Item.source == "chunk_cache",
                Item.external_id.like(f"chunk:{chunk_item_id}:%"),
            )
            .order_by(Item.id.asc())
        ).all()
        if cached_rows:
            return [(row[0], row[1]) for row in cached_rows]

    prompt = (
        f"Generate {count} flashcards from the following study material:\n\n{text}"
    )
    raw = llm_json_fn(prompt, system=_SYSTEM_PROMPT)
    pairs = _parse_cards(raw)

    created: list[tuple[Item, Review]] = []
    for idx, pair in enumerate(pairs):
        source = "chunk_cache" if chunk_item_id is not None else "manual"
        ext_id = f"chunk:{chunk_item_id}:{idx}" if chunk_item_id is not None else None
        item = Item(
            type="flashcard",
            topic_id=topic_id,
            title=pair.front[:80],
            content=pair.front,
            answer=pair.back,
            source=source,
            external_id=ext_id,
        )
        db.add(item)
        db.flush()

        review = Review(item_id=item.id)
        db.add(review)
        created.append((item, review))

    db.commit()
    for item, review in created:
        db.refresh(item)
        db.refresh(review)
    return created
