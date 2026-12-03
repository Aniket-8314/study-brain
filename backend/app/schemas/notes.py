from pydantic import BaseModel, Field


class NoteChunkOut(BaseModel):
    id: int
    title: str | None = None
    content: str
    source: str | None = None
    page: int | None = None
    topic_id: int | None = None
    score: float | None = None

    model_config = {"from_attributes": True}


class NoteUploadOut(BaseModel):
    filename: str
    chunks_created: int
    topic_id: int | None = None


class NoteAskIn(BaseModel):
    question: str = Field(min_length=1)
    topic_id: int | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class NoteAskOut(BaseModel):
    answer: str
    citations: list[NoteChunkOut]
