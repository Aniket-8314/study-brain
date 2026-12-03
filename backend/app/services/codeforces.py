from datetime import datetime, timezone
import time
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Attempt, Item, ItemTopic, Preference, Topic
from app.services.embeddings import embed

CF_API_BASE = "https://codeforces.com/api"


class CodeforcesError(RuntimeError):
    """Raised when the Codeforces API returns an error or invalid payload."""


def problem_external_id(contest_id: int | str, index: str) -> str:
    return f"{contest_id}{index}"


def problem_url(external_id: str) -> str:
    # Split trailing index letters/digits from leading contest digits
    split_at = 0
    while split_at < len(external_id) and external_id[split_at].isdigit():
        split_at += 1
    contest_id = external_id[:split_at]
    index = external_id[split_at:]
    if not contest_id or not index:
        return "https://codeforces.com/problemset"
    return f"https://codeforces.com/problemset/problem/{contest_id}/{index}"


def normalize_problem(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a Codeforces problem dict into our Item fields."""
    contest_id = raw.get("contestId", "")
    index = raw.get("index", "")
    ext_id = problem_external_id(contest_id, index)
    name = raw.get("name", ext_id)
    tags = [str(t).strip().lower() for t in raw.get("tags", []) if str(t).strip()]
    rating = raw.get("rating")
    tag_str = ", ".join(tags) if tags else "untagged"
    return {
        "external_id": ext_id,
        "title": f"{ext_id} - {name}",
        "content": f"{name}\nTags: {tag_str}\nRating: {rating or 'unrated'}",
        "difficulty": int(rating) if isinstance(rating, int) else None,
        "tags": tags,
    }


def normalize_submission(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize a Codeforces submission dict into Attempt + problem metadata."""
    sub_id = raw.get("id")
    problem = raw.get("problem")
    if sub_id is None or not isinstance(problem, dict):
        return None
    norm_prob = normalize_problem(problem)
    created_sec = raw.get("creationTimeSeconds")
    created_at = (
        datetime.fromtimestamp(created_sec, tz=timezone.utc)
        if isinstance(created_sec, (int, float))
        else datetime.now(timezone.utc)
    )
    return {
        "external_sub_id": int(sub_id),
        "verdict": str(raw.get("verdict") or "UNKNOWN"),
        "created_at": created_at,
        "problem": norm_prob,
    }


def _get_json(client: httpx.Client, path: str, params: dict[str, Any] | None = None) -> Any:
    resp = client.get(f"{CF_API_BASE}/{path}", params=params)
    resp.raise_for_status()
    data = resp.json()
    if data.get("status") != "OK":
        raise CodeforcesError(data.get("comment") or f"CF API error on {path}")
    return data["result"]


def _get_or_create_cp_topics(db: Session, tag_names: set[str]) -> dict[str, Topic]:
    if not tag_names:
        return {}
    existing = {
        t.name: t
        for t in db.scalars(
            select(Topic).where(Topic.domain == "cp", Topic.name.in_(tag_names))
        )
    }
    for name in tag_names:
        if name not in existing:
            topic = Topic(name=name, domain="cp")
            db.add(topic)
            existing[name] = topic
    db.flush()
    return existing


def sync_problemset(
    db: Session,
    *,
    limit: int = 500,
    embed_problems: bool = True,
    client: httpx.Client | None = None,
) -> int:
    """Fetch Codeforces problemset and upsert up to `limit` problems into items."""
    own_client = client is None
    http = client or httpx.Client(timeout=30.0)
    try:
        result = _get_json(http, "problemset.problems")
    finally:
        if own_client:
            http.close()

    raw_problems = result.get("problems", [])[:limit]
    normalized = [normalize_problem(p) for p in raw_problems]
    if not normalized:
        return 0

    all_tags = {tag for p in normalized for tag in p["tags"]}
    topic_map = _get_or_create_cp_topics(db, all_tags)

    ext_ids = [p["external_id"] for p in normalized]
    existing_items = {
        it.external_id: it
        for it in db.scalars(
            select(Item).where(
                Item.source == "codeforces", Item.external_id.in_(ext_ids)
            )
        )
    }

    to_embed_items: list[Item] = []
    upserted = 0
    for p in normalized:
        item = existing_items.get(p["external_id"])
        primary_topic = topic_map[p["tags"][0]].id if p["tags"] else None
        if item is None:
            item = Item(
                type="problem",
                topic_id=primary_topic,
                title=p["title"],
                content=p["content"],
                source="codeforces",
                external_id=p["external_id"],
                difficulty=p["difficulty"],
            )
            db.add(item)
            db.flush()
            existing_items[p["external_id"]] = item
            for tag in p["tags"]:
                db.add(ItemTopic(item_id=item.id, topic_id=topic_map[tag].id))
            to_embed_items.append(item)
            upserted += 1
        elif item.embedding is None and embed_problems:
            to_embed_items.append(item)

    if embed_problems and to_embed_items:
        vectors = embed([it.content for it in to_embed_items])
        for it, vec in zip(to_embed_items, vectors, strict=True):
            it.embedding = vec

    db.commit()
    return upserted


def sync_user_submissions(
    db: Session,
    *,
    handle: str,
    count: int = 200,
    client: httpx.Client | None = None,
    sleep_fn: Any = time.sleep,
) -> dict[str, int]:
    """Fetch recent Codeforces submissions and user rating, upserting attempts."""
    own_client = client is None
    http = client or httpx.Client(timeout=30.0)
    try:
        user_info = _get_json(http, "user.info", params={"handles": handle})
        rating = int(user_info[0].get("rating") or 1200) if user_info else 1200
        sleep_fn(2.0)  # Respect Codeforces ~1 req / 2s guideline
        subs_raw = _get_json(
            http, "user.status", params={"handle": handle, "from": 1, "count": count}
        )
    finally:
        if own_client:
            http.close()

    # Store latest CF rating in preferences
    pref = db.get(Preference, "cf_rating")
    if pref is None:
        db.add(Preference(key="cf_rating", value=rating))
    else:
        pref.value = rating

    subs = [s for r in subs_raw if (s := normalize_submission(r)) is not None]
    if not subs:
        db.commit()
        return {"submissions_added": 0, "rating": rating}

    sub_ids = [s["external_sub_id"] for s in subs]
    existing_sub_ids = set(
        db.scalars(select(Attempt.external_sub_id).where(Attempt.external_sub_id.in_(sub_ids)))
    )

    all_tags = {tag for s in subs for tag in s["problem"]["tags"]}
    topic_map = _get_or_create_cp_topics(db, all_tags)

    ext_ids = list({s["problem"]["external_id"] for s in subs})
    item_map = {
        it.external_id: it
        for it in db.scalars(
            select(Item).where(
                Item.source == "codeforces", Item.external_id.in_(ext_ids)
            )
        )
    }

    added = 0
    for s in subs:
        if s["external_sub_id"] in existing_sub_ids:
            continue
        p = s["problem"]
        item = item_map.get(p["external_id"])
        if item is None:
            primary_topic = topic_map[p["tags"][0]].id if p["tags"] else None
            item = Item(
                type="problem",
                topic_id=primary_topic,
                title=p["title"],
                content=p["content"],
                source="codeforces",
                external_id=p["external_id"],
                difficulty=p["difficulty"],
            )
            db.add(item)
            db.flush()
            item_map[p["external_id"]] = item
            for tag in p["tags"]:
                db.add(ItemTopic(item_id=item.id, topic_id=topic_map[tag].id))

        db.add(
            Attempt(
                item_id=item.id,
                verdict=s["verdict"],
                external_sub_id=s["external_sub_id"],
                created_at=s["created_at"],
            )
        )
        existing_sub_ids.add(s["external_sub_id"])
        added += 1

    db.commit()
    return {"submissions_added": added, "rating": rating}
