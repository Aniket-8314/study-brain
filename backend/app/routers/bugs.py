from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.db import get_db
from app.models.core import Item, Mistake
from app.services.embeddings import embed_one

router = APIRouter(
    prefix="/bugs",
    tags=["bugs"],
    dependencies=[Depends(verify_token)],
)


class BugIn(BaseModel):
    type: str = Field(default="bug", pattern="^(bug|snippet)$")
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    answer: str | None = None
    source: str | None = "journal"


class BugOut(BaseModel):
    id: int
    type: str
    title: str | None
    content: str
    answer: str | None
    created_at: datetime


class BugPatternOut(BaseModel):
    category: str
    count: int


@router.post("", response_model=BugOut)
def create_bug_or_snippet(
    payload: BugIn,
    db: Session = Depends(get_db),
) -> BugOut:
    """Save a bug journal entry or reusable code snippet with embedding."""
    vec = embed_one(f"{payload.title}\n{payload.content}")
    item = Item(
        type=payload.type,
        title=payload.title.strip(),
        content=payload.content.strip(),
        answer=payload.answer.strip() if payload.answer else None,
        source=payload.source,
        embedding=vec,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return BugOut(
        id=item.id,
        type=item.type,
        title=item.title,
        content=item.content,
        answer=item.answer,
        created_at=item.created_at,
    )


@router.get("", response_model=list[BugOut])
def search_bugs_and_snippets(
    q: str | None = Query(default=None),
    limit: int = Query(default=15, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[BugOut]:
    """List or semantically search bugs and snippets."""
    stmt = select(Item).where(Item.type.in_(["bug", "snippet"]))
    if q and q.strip():
        vec = embed_one(q.strip())
        stmt = stmt.where(Item.embedding.is_not(None)).order_by(
            Item.embedding.cosine_distance(vec).asc()
        )
    else:
        stmt = stmt.order_by(Item.created_at.desc())

    rows = db.scalars(stmt.limit(limit)).all()
    return [
        BugOut(
            id=it.id,
            type=it.type,
            title=it.title,
            content=it.content,
            answer=it.answer,
            created_at=it.created_at,
        )
        for it in rows
    ]


@router.get("/patterns", response_model=list[BugPatternOut])
def get_mistake_patterns(db: Session = Depends(get_db)) -> list[BugPatternOut]:
    """Aggregate logged mistake categories by frequency."""
    rows = db.execute(
        select(Mistake.category, func.count(Mistake.id).label("cnt"))
        .where(Mistake.category.is_not(None))
        .group_by(Mistake.category)
        .order_by(func.count(Mistake.id).desc())
    ).all()
    return [BugPatternOut(category=cat, count=int(cnt)) for cat, cnt in rows]
