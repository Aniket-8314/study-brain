from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import verify_token
from app.db import get_db
from app.models.core import Attempt, Item, ItemTopic, Mistake, Preference, Topic
from app.schemas.cp import (
    CPSyncIn,
    CPSyncOut,
    CPWeaknessOut,
    HeatmapRow,
    LeetCodeSyncIn,
    LeetCodeSyncOut,
    ManualProblemIn,
    MistakeIn,
    MistakeOut,
    ProblemOut,
    StressTestIn,
    StressTestOut,
    TopicWeaknessOut,
)
from app.services.codeforces import (
    problem_url,
    sync_problemset,
    sync_user_submissions,
)
from app.services.leetcode import (
    LeetCodeError,
    get_leetcode_analytics,
    leetcode_url,
    log_manual_problem,
    recommend_leetcode_problems,
    sync_leetcode_submissions,
)
from app.services.llm import generate_json
from app.services.recommender import find_similar_problems, recommend_next_problems
from app.services.weakness import get_weak_topics

router = APIRouter(
    prefix="/cp",
    tags=["cp"],
    dependencies=[Depends(verify_token)],
)


def _get_rating(db: Session) -> int:
    pref = db.get(Preference, "cf_rating")
    if pref and isinstance(pref.value, int):
        return pref.value
    return 1200


def _problem_out(
    item: Item, *, topic: str | None = None, score: float | None = None
) -> ProblemOut:
    ext = item.external_id or ""
    url = leetcode_url(ext) if item.source == "leetcode" else problem_url(ext)
    return ProblemOut(
        id=item.id,
        external_id=item.external_id,
        title=item.title,
        difficulty=item.difficulty,
        url=url,
        topic=topic,
        score=score,
    )


@router.post("/sync", response_model=CPSyncOut)
def sync_codeforces(
    payload: CPSyncIn | None = None,
    db: Session = Depends(get_db),
) -> CPSyncOut:
    """Sync Codeforces submissions (and optionally problemset) into the DB."""
    req = payload or CPSyncIn()
    handle = (req.handle or settings.cf_handle).strip()
    if not handle:
        raise HTTPException(status_code=400, detail="Codeforces handle is required")

    problems_upserted = 0
    if req.include_problemset:
        problems_upserted = sync_problemset(db, limit=req.problemset_limit)

    sub_res = sync_user_submissions(db, handle=handle)
    return CPSyncOut(
        handle=handle,
        rating=sub_res["rating"],
        submissions_added=sub_res["submissions_added"],
        problems_upserted=problems_upserted,
    )


@router.get("/weakness", response_model=CPWeaknessOut)
def get_cp_weakness(
    limit: int = Query(default=12, ge=1, le=30),
    db: Session = Depends(get_db),
) -> CPWeaknessOut:
    """Return ranked weak CP topics and a 6-week activity heatmap."""
    rating = _get_rating(db)
    weak = get_weak_topics(db, domain="cp", your_rating=rating, limit=limit)

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(weeks=6)
    topic_ids = [w.topic_id for w in weak]
    weekly_counts: dict[int, list[int]] = {tid: [0] * 6 for tid in topic_ids}

    if topic_ids:
        rows = db.execute(
            select(ItemTopic.topic_id, Attempt.created_at)
            .join(Attempt, Attempt.item_id == ItemTopic.item_id)
            .where(
                ItemTopic.topic_id.in_(topic_ids),
                Attempt.created_at >= cutoff,
            )
        ).all()
        for tid, created_at in rows:
            weeks_ago = int((now - created_at).total_seconds() // (7 * 86400))
            if 0 <= weeks_ago < 6:
                weekly_counts[tid][5 - weeks_ago] += 1

    return CPWeaknessOut(
        rating=rating,
        topics=[
            TopicWeaknessOut(
                topic_id=w.topic_id,
                topic_name=w.topic_name,
                domain=w.domain,
                weakness=w.weakness,
                attempts=w.attempts,
                failures=w.failures,
            )
            for w in weak
        ],
        heatmap=[
            HeatmapRow(
                topic_name=w.topic_name,
                weakness=w.weakness,
                weeks=weekly_counts[w.topic_id],
            )
            for w in weak
        ],
    )


@router.get("/similar/{item_id}", response_model=list[ProblemOut])
def get_similar_problems(
    item_id: int,
    limit: int = Query(default=8, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[ProblemOut]:
    """Find unsolved problems semantically similar to item_id."""
    if db.get(Item, item_id) is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    items = find_similar_problems(db, item_id, limit=limit)
    return [_problem_out(it) for it in items]


@router.get("/recommend", response_model=list[ProblemOut])
def get_recommendations(
    limit: int = Query(default=6, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[ProblemOut]:
    """Recommend unsolved problems targeting weak topics near your rating."""
    rating = _get_rating(db)
    recs = recommend_next_problems(db, your_rating=rating, limit=limit)
    return [_problem_out(it, topic=topic, score=score) for it, score, topic in recs]


@router.get("/recent-failures", response_model=list[ProblemOut])
def get_recent_failures(
    limit: int = Query(default=10, ge=1, le=30),
    db: Session = Depends(get_db),
) -> list[ProblemOut]:
    """Return recently failed CP problems for mistake tagging and similar lookup."""
    rows = db.execute(
        select(Item, Attempt.verdict)
        .join(Attempt, Attempt.item_id == Item.id)
        .where(Item.type == "problem", Attempt.verdict != "OK")
        .order_by(Attempt.created_at.desc())
        .limit(limit * 3)
    ).all()

    seen: set[int] = set()
    out: list[ProblemOut] = []
    for item, verdict in rows:
        if item.id in seen:
            continue
        seen.add(item.id)
        out.append(_problem_out(item, topic=verdict))
        if len(out) >= limit:
            break
    return out


@router.post("/{item_id}/mistake", response_model=MistakeOut)
def tag_mistake(
    item_id: int,
    payload: MistakeIn,
    db: Session = Depends(get_db),
) -> MistakeOut:
    """Log a mistake category and note for a problem."""
    if db.get(Item, item_id) is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    mistake = Mistake(
        item_id=item_id,
        category=payload.category.strip(),
        note=payload.note.strip() if payload.note else None,
    )
    db.add(mistake)
    db.commit()
    db.refresh(mistake)
    return MistakeOut(
        id=mistake.id,
        item_id=item_id,
        category=mistake.category,
        note=mistake.note,
    )


@router.get("/upsolve", response_model=list[ProblemOut])
def get_upsolve_queue(
    limit: int = Query(default=15, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[ProblemOut]:
    """Return problems with failed attempts and zero OK submissions (upsolve queue)."""
    solved_ids = set(
        db.scalars(select(Attempt.item_id).where(Attempt.verdict == "OK").distinct())
    )
    rows = db.execute(
        select(Item, Attempt.verdict)
        .join(Attempt, Attempt.item_id == Item.id)
        .where(Item.type == "problem", Attempt.verdict != "OK")
        .order_by(Attempt.created_at.desc())
        .limit(limit * 4)
    ).all()

    seen: set[int] = set()
    queue: list[ProblemOut] = []
    for item, verdict in rows:
        if item.id in solved_ids or item.id in seen:
            continue
        seen.add(item.id)
        queue.append(_problem_out(item, topic=verdict))
        if len(queue) >= limit:
            break
    return queue


@router.post("/stress-test", response_model=StressTestOut)
def generate_stress_test(payload: StressTestIn) -> StressTestOut:
    """Generate a random test-case generator and stress-test instructions."""
    system = (
        "You are a competitive programming coach. Return ONLY JSON with keys "
        '"generator_code" (a clean, runnable random test generator in Python 3 for small N <= 20 edge-case stress testing) '
        'and "instructions" (concise steps to diff brute vs optimal solution).'
    )
    prompt = (
        f"Target solution language: {payload.language}\n"
        f"Constraints: {payload.constraints}\n"
        f"Problem summary: {payload.problem_summary}"
    )
    data = generate_json(prompt, system=system)
    return StressTestOut(
        generator_code=str(data.get("generator_code", "")),
        instructions=str(data.get("instructions", "")),
    )


@router.post("/leetcode/sync", response_model=LeetCodeSyncOut)
def sync_leetcode(
    payload: LeetCodeSyncIn,
    db: Session = Depends(get_db),
) -> LeetCodeSyncOut:
    """Sync recent accepted LeetCode submissions via unofficial GraphQL."""
    try:
        res = sync_leetcode_submissions(
            db, username=payload.username.strip(), limit=payload.limit
        )
        return LeetCodeSyncOut(**res)
    except LeetCodeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/manual", response_model=ProblemOut)
def log_manual(
    payload: ManualProblemIn,
    db: Session = Depends(get_db),
) -> ProblemOut:
    """Manually log any LeetCode or CP problem attempt (zero-risk fallback)."""
    item = log_manual_problem(
        db,
        title=payload.title,
        slug=payload.slug,
        source=payload.source,
        difficulty=payload.difficulty,
        tags=payload.tags,
        verdict=payload.verdict,
    )
    return _problem_out(item, topic=payload.verdict)


@router.get("/leetcode/analytics")
def leetcode_analytics(
    limit: int = Query(default=15, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return LeetCode profile stats, top tags, and synced problems with URLs."""
    return get_leetcode_analytics(db, limit=limit)


@router.get("/leetcode/recommend")
def leetcode_recommend(
    limit: int = Query(default=6, ge=1, le=15),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    """Recommend unsolved LeetCode problems based on mistakes and less-covered topics."""
    return recommend_leetcode_problems(db, limit=limit)
