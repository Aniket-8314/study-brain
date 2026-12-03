from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Attempt, Item, ItemTopic, Topic

DEFAULT_PRIOR = 2.0
HALF_LIFE_DAYS = 30.0
LOOKBACK_DAYS = 90


@dataclass(frozen=True)
class AttemptSample:
    age_days: float
    failed: bool
    problem_rating: int | None = None


@dataclass(frozen=True)
class TopicWeakness:
    topic_id: int
    topic_name: str
    domain: str
    weakness: float
    attempts: int
    failures: int


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def compute_topic_weakness(
    samples: list[AttemptSample],
    *,
    your_rating: int = 1200,
    prior: float = DEFAULT_PRIOR,
) -> float:
    """Compute time-decayed, difficulty-adjusted weakness score in [0, 1]."""
    if not samples:
        return 0.5

    weighted_fails = 0.0
    total_weight = 0.0
    base_rating = max(800, your_rating)

    for s in samples:
        w = math.exp(-max(0.0, s.age_days) / HALF_LIFE_DAYS)
        fail = 1.0 if s.failed else 0.0
        if s.problem_rating is not None:
            diff = _clamp(s.problem_rating / base_rating, 0.5, 1.5)
        else:
            diff = 1.0
        weighted_fails += w * fail * (2.0 - diff)
        total_weight += w

    return round((weighted_fails + prior * 0.5) / (total_weight + prior), 4)


def get_weak_topics(
    db: Session,
    *,
    domain: str | None = "cp",
    your_rating: int = 1200,
    limit: int = 15,
    now: datetime | None = None,
) -> list[TopicWeakness]:
    """Aggregate last-90-day attempts per topic and rank by weakness descending."""
    ref_now = now or datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(days=LOOKBACK_DAYS)

    # Pull attempts joined with item and topic (via item_topics or primary item.topic_id)
    stmt = (
        select(Topic, Attempt, Item)
        .join(ItemTopic, ItemTopic.topic_id == Topic.id)
        .join(Item, Item.id == ItemTopic.item_id)
        .join(Attempt, Attempt.item_id == Item.id)
        .where(Attempt.created_at >= cutoff)
    )
    if domain is not None:
        stmt = stmt.where(Topic.domain == domain)

    rows = db.execute(stmt).all()
    grouped: dict[int, tuple[Topic, list[AttemptSample]]] = {}

    for topic, attempt, item in rows:
        age_days = (ref_now - attempt.created_at).total_seconds() / 86400.0
        if attempt.quality is not None:
            failed = attempt.quality < 3
        else:
            failed = attempt.verdict not in ("OK", "correct")

        sample = AttemptSample(
            age_days=age_days,
            failed=failed,
            problem_rating=item.difficulty,
        )
        if topic.id not in grouped:
            grouped[topic.id] = (topic, [])
        grouped[topic.id][1].append(sample)

    results: list[TopicWeakness] = []
    for topic, samples in grouped.values():
        score = compute_topic_weakness(samples, your_rating=your_rating)
        failures = sum(1 for s in samples if s.failed)
        results.append(
            TopicWeakness(
                topic_id=topic.id,
                topic_name=topic.name,
                domain=topic.domain,
                weakness=score,
                attempts=len(samples),
                failures=failures,
            )
        )

    results.sort(key=lambda r: r.weakness, reverse=True)
    return results[:limit]
