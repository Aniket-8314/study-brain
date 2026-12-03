from datetime import datetime

from pydantic import BaseModel, Field


class FlashcardGenerateIn(BaseModel):
    item_id: int | None = None
    text: str | None = None
    topic_id: int | None = None
    count: int = Field(default=4, ge=1, le=8)


class FlashcardOut(BaseModel):
    id: int
    front: str
    back: str
    topic_id: int | None = None
    ease: float
    interval_days: int
    repetitions: int
    due_at: datetime


class FlashcardGradeIn(BaseModel):
    quality: int = Field(ge=0, le=5)


class FlashcardGradeOut(BaseModel):
    item_id: int
    ease: float
    interval_days: int
    repetitions: int
    due_at: datetime
