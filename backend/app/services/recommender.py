from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Attempt, Item, ItemTopic
from app.services.embeddings import embed_one
from app.services.weakness import get_weak_topics


def _solved_item_ids(db: Session) -> set[int]:
    return set(
        db.scalars(
            select(Attempt.item_id).where(Attempt.verdict == "OK").distinct()
        )
    )


def find_similar_problems(
    db: Session, item_id: int, *, limit: int = 10
) -> list[Item]:
    """Find unsolved problems semantically similar to `item_id`, sorted easy to hard."""
    target = db.get(Item, item_id)
    if target is None:
        return []

    vec = target.embedding
    if vec is None:
        vec = embed_one(target.content)

    solved = _solved_item_ids(db)
    solved.add(item_id)

    distance = Item.embedding.cosine_distance(vec).label("distance")
    candidates = db.scalars(
        select(Item)
        .where(
            Item.type == "problem",
            Item.embedding.is_not(None),
            Item.id.notin_(solved),
        )
        .order_by(distance.asc())
        .limit(limit)
    ).all()

    return sorted(
        candidates,
        key=lambda it: (it.difficulty is None, it.difficulty or 9999),
    )


def recommend_next_problems(
    db: Session,
    *,
    your_rating: int = 1200,
    limit: int = 6,
) -> list[tuple[Item, float, str]]:
    """Recommend unsolved problems targeting your top 3 weak topics near your rating."""
    weak = get_weak_topics(db, domain="cp", your_rating=your_rating, limit=3)
    if not weak:
        return []

    weak_map = {w.topic_id: w for w in weak}
    solved = _solved_item_ids(db)
    lo, hi = max(800, your_rating - 100), your_rating + 200

    stmt = (
        select(Item, ItemTopic.topic_id)
        .join(ItemTopic, ItemTopic.item_id == Item.id)
        .where(
            Item.type == "problem",
            ItemTopic.topic_id.in_(list(weak_map.keys())),
            Item.difficulty.is_not(None),
            Item.difficulty >= lo,
            Item.difficulty <= hi,
        )
    )
    if solved:
        stmt = stmt.where(Item.id.notin_(solved))

    rows = db.execute(stmt.limit(100)).all()

    scored: dict[int, tuple[Item, float, str]] = {}
    for item, tid in rows:
        tw = weak_map[tid]
        # Closer to your_rating + 50 gets a small tie-break boost
        rating_fit = 1.0 - abs((item.difficulty or your_rating) - (your_rating + 50)) / 300.0
        score = round(tw.weakness + 0.15 * max(0.0, rating_fit), 4)
        prev = scored.get(item.id)
        if prev is None or score > prev[1]:
            scored[item.id] = (item, score, tw.topic_name)

    ranked = sorted(scored.values(), key=lambda x: x[1], reverse=True)
    return ranked[:limit]
