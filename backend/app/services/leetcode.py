from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.core import Attempt, Item, ItemTopic, Mistake, Preference, Topic
from app.services.weakness import get_weak_topics

LC_GRAPHQL_URL = "https://leetcode.com/graphql"

_DIFFICULTY_RATING = {
    "easy": 1000,
    "medium": 1400,
    "hard": 1800,
}

_RECENT_AC_QUERY = """
query recentAcSubmissions($username: String!, $limit: Int!) {
  recentAcSubmissionList(username: $username, limit: $limit) {
    id
    title
    titleSlug
    timestamp
  }
}
"""

_QUESTION_DETAIL_QUERY = """
query questionData($titleSlug: String!) {
  question(titleSlug: $titleSlug) {
    questionId
    title
    titleSlug
    difficulty
    topicTags {
      name
      slug
    }
  }
}
"""

_USER_PROFILE_QUERY = """
query userProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile {
      ranking
    }
    submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
      }
    }
  }
}
"""

_TAG_PROBLEMS_QUERY = """
query problemsetQuestionList($categorySlug: String, $limit: Int, $skip: Int, $filters: QuestionListFilterInput) {
  problemsetQuestionList: questionList(
    categorySlug: $categorySlug
    limit: $limit
    skip: $skip
    filters: $filters
  ) {
    questions: data {
      title
      titleSlug
      difficulty
      paidOnly: isPaidOnly
    }
  }
}
"""

_CORE_LC_TOPICS: list[tuple[str, str]] = [
    ("dynamic programming", "dynamic-programming"),
    ("binary search", "binary-search"),
    ("sliding window", "sliding-window"),
    ("two pointers", "two-pointers"),
    ("graph", "graph"),
    ("tree", "tree"),
    ("backtracking", "backtracking"),
    ("greedy", "greedy"),
    ("heap (priority queue)", "heap-priority-queue"),
    ("monotonic stack", "monotonic-stack"),
]

_FALLBACK_BY_TAG: dict[str, list[tuple[str, str, str]]] = {
    "dynamic-programming": [
        ("House Robber", "house-robber", "Medium"),
        ("Coin Change", "coin-change", "Medium"),
        ("Longest Increasing Subsequence", "longest-increasing-subsequence", "Medium"),
    ],
    "binary-search": [
        ("Koko Eating Bananas", "koko-eating-bananas", "Medium"),
        ("Search in Rotated Sorted Array", "search-in-rotated-sorted-array", "Medium"),
        ("Find Minimum in Rotated Sorted Array", "find-minimum-in-rotated-sorted-array", "Medium"),
    ],
    "sliding-window": [
        ("Longest Substring Without Repeating Characters", "longest-substring-without-repeating-characters", "Medium"),
        ("Minimum Window Substring", "minimum-window-substring", "Hard"),
        ("Permutation in String", "permutation-in-string", "Medium"),
    ],
    "two-pointers": [
        ("3Sum", "3sum", "Medium"),
        ("Container With Most Water", "container-with-most-water", "Medium"),
    ],
    "graph": [
        ("Number of Islands", "number-of-islands", "Medium"),
        ("Course Schedule", "course-schedule", "Medium"),
        ("Rotting Oranges", "rotting-oranges", "Medium"),
    ],
    "tree": [
        ("Lowest Common Ancestor of a Binary Tree", "lowest-common-ancestor-of-a-binary-tree", "Medium"),
        ("Binary Tree Level Order Traversal", "binary-tree-level-order-traversal", "Medium"),
    ],
    "backtracking": [
        ("Subsets", "subsets", "Medium"),
        ("Combination Sum", "combination-sum", "Medium"),
    ],
    "greedy": [
        ("Jump Game", "jump-game", "Medium"),
        ("Gas Station", "gas-station", "Medium"),
    ],
    "heap-priority-queue": [
        ("Kth Largest Element in an Array", "kth-largest-element-in-an-array", "Medium"),
        ("Task Scheduler", "task-scheduler", "Medium"),
    ],
    "monotonic-stack": [
        ("Daily Temperatures", "daily-temperatures", "Medium"),
        ("Largest Rectangle in Histogram", "largest-rectangle-in-histogram", "Hard"),
    ],
}


class LeetCodeError(RuntimeError):
    """Raised when LeetCode GraphQL fails or returns an unexpected response."""


def leetcode_url(slug: str) -> str:
    return f"https://leetcode.com/problems/{slug}/"


def difficulty_to_rating(difficulty: str | None) -> int | None:
    if not difficulty:
        return None
    return _DIFFICULTY_RATING.get(difficulty.strip().lower())


def _graphql(
    client: httpx.Client, query: str, variables: dict[str, Any]
) -> dict[str, Any]:
    resp = client.post(
        LC_GRAPHQL_URL,
        json={"query": query, "variables": variables},
        headers={"Content-Type": "application/json", "Referer": "https://leetcode.com"},
    )
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("errors"):
        raise LeetCodeError(str(payload["errors"]))
    return payload.get("data") or {}


def _get_or_create_cp_topics(db: Session, tags: list[str]) -> dict[str, Topic]:
    clean = {t.strip().lower() for t in tags if t.strip()}
    if not clean:
        return {}
    existing = {
        t.name: t
        for t in db.scalars(
            select(Topic).where(Topic.domain == "cp", Topic.name.in_(clean))
        )
    }
    for name in clean:
        if name not in existing:
            topic = Topic(name=name, domain="cp")
            db.add(topic)
            existing[name] = topic
    db.flush()
    return existing


def parse_profile_stats(data: dict[str, Any]) -> dict[str, int]:
    """Extract Easy/Medium/Hard/Total solved and ranking from LeetCode GraphQL."""
    user = data.get("matchedUser") or {}
    ranking = int((user.get("profile") or {}).get("ranking") or 0)
    counts = {"All": 0, "Easy": 0, "Medium": 0, "Hard": 0}
    for row in (user.get("submitStatsGlobal") or {}).get("acSubmissionNum") or []:
        diff = row.get("difficulty")
        if diff in counts:
            counts[diff] = int(row.get("count") or 0)
    return {
        "ranking": ranking,
        "total_solved": counts["All"],
        "easy_solved": counts["Easy"],
        "medium_solved": counts["Medium"],
        "hard_solved": counts["Hard"],
    }


def _save_pref(db: Session, key: str, value: Any) -> None:
    pref = db.get(Preference, key)
    if pref is None:
        db.add(Preference(key=key, value=value))
    else:
        pref.value = value


def sync_leetcode_submissions(
    db: Session,
    *,
    username: str,
    limit: int = 15,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Fetch LeetCode profile stats and recent accepted submissions via GraphQL."""
    own = client is None
    http = client or httpx.Client(timeout=20.0)
    try:
        prof_data = _graphql(http, _USER_PROFILE_QUERY, {"username": username})
        stats = parse_profile_stats(prof_data)
        _save_pref(db, "lc_username", username)
        _save_pref(db, "lc_stats", stats)

        data = _graphql(http, _RECENT_AC_QUERY, {"username": username, "limit": limit})
        subs = data.get("recentAcSubmissionList") or []
        if not subs:
            return {"username": username, "submissions_added": 0}

        sub_ids = [int(s["id"]) for s in subs if s.get("id")]
        existing_subs = set(
            db.scalars(
                select(Attempt.external_sub_id).where(
                    Attempt.external_sub_id.in_(sub_ids)
                )
            )
        )

        slugs = list({str(s["titleSlug"]) for s in subs if s.get("titleSlug")})
        item_map = {
            it.external_id: it
            for it in db.scalars(
                select(Item).where(
                    Item.source == "leetcode", Item.external_id.in_(slugs)
                )
            )
        }

        added = 0
        for s in subs:
            sub_id = int(s["id"])
            if sub_id in existing_subs:
                continue
            slug = str(s["titleSlug"])
            item = item_map.get(slug)
            if item is None:
                q_data = (
                    _graphql(http, _QUESTION_DETAIL_QUERY, {"titleSlug": slug}).get(
                        "question"
                    )
                    or {}
                )
                tags = [
                    str(t["name"]).lower()
                    for t in (q_data.get("topicTags") or [])
                    if t.get("name")
                ]
                diff_str = q_data.get("difficulty")
                topic_map = _get_or_create_cp_topics(db, tags)
                primary_tid = topic_map[tags[0]].id if tags else None

                item = Item(
                    type="problem",
                    topic_id=primary_tid,
                    title=q_data.get("title") or s.get("title") or slug,
                    content=f"{s.get('title', slug)}\nTags: {', '.join(tags) or 'untagged'}\nDifficulty: {diff_str or 'unknown'}",
                    source="leetcode",
                    external_id=slug,
                    difficulty=difficulty_to_rating(diff_str),
                )
                db.add(item)
                db.flush()
                item_map[slug] = item
                for tag in tags:
                    db.add(ItemTopic(item_id=item.id, topic_id=topic_map[tag].id))

            ts = int(s.get("timestamp") or 0)
            created_at = (
                datetime.fromtimestamp(ts, tz=timezone.utc)
                if ts > 0
                else datetime.now(timezone.utc)
            )
            db.add(
                Attempt(
                    item_id=item.id,
                    verdict="OK",
                    external_sub_id=sub_id,
                    created_at=created_at,
                )
            )
            existing_subs.add(sub_id)
            added += 1

        db.commit()
        return {"username": username, "submissions_added": added}
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise LeetCodeError(f"LeetCode sync failed: {exc}") from exc
    finally:
        if own:
            http.close()


def log_manual_problem(
    db: Session,
    *,
    title: str,
    slug: str | None = None,
    source: str = "leetcode",
    difficulty: int | None = None,
    tags: list[str] | None = None,
    verdict: str = "OK",
) -> Item:
    """Zero-risk manual problem + attempt logger."""
    clean_slug = (slug or title.lower().replace(" ", "-")).strip()
    clean_tags = [t.strip().lower() for t in (tags or []) if t.strip()]
    topic_map = _get_or_create_cp_topics(db, clean_tags)

    item = db.scalar(
        select(Item).where(Item.source == source, Item.external_id == clean_slug)
    )
    if item is None:
        primary_tid = topic_map[clean_tags[0]].id if clean_tags else None
        item = Item(
            type="problem",
            topic_id=primary_tid,
            title=title.strip(),
            content=f"{title.strip()}\nTags: {', '.join(clean_tags) or 'untagged'}",
            source=source,
            external_id=clean_slug,
            difficulty=difficulty,
        )
        db.add(item)
        db.flush()
        for tag in clean_tags:
            db.add(ItemTopic(item_id=item.id, topic_id=topic_map[tag].id))

    db.add(Attempt(item_id=item.id, verdict=verdict.strip().upper()))
    db.commit()
    db.refresh(item)
    return item


def get_leetcode_analytics(db: Session, *, limit: int = 15) -> dict[str, Any]:
    """Return cached LeetCode profile stats, recent problems, and tag breakdown."""
    uname_pref = db.get(Preference, "lc_username")
    stats_pref = db.get(Preference, "lc_stats")
    username = str(uname_pref.value) if uname_pref and uname_pref.value else ""
    stats = (
        stats_pref.value
        if stats_pref and isinstance(stats_pref.value, dict)
        else {
            "ranking": 0,
            "total_solved": 0,
            "easy_solved": 0,
            "medium_solved": 0,
            "hard_solved": 0,
        }
    )

    recent_items = db.scalars(
        select(Item)
        .where(Item.type == "problem", Item.source == "leetcode")
        .order_by(Item.created_at.desc())
        .limit(limit)
    ).all()

    tag_rows = db.execute(
        select(Topic.name, func.count(ItemTopic.item_id))
        .join(ItemTopic, ItemTopic.topic_id == Topic.id)
        .join(Item, Item.id == ItemTopic.item_id)
        .where(Item.source == "leetcode")
        .group_by(Topic.name)
        .order_by(func.count(ItemTopic.item_id).desc())
        .limit(8)
    ).all()

    return {
        "username": username,
        **stats,
        "top_tags": [{"tag": name, "count": int(cnt)} for name, cnt in tag_rows],
        "recent_problems": [
            {
                "id": it.id,
                "external_id": it.external_id,
                "title": it.title,
                "difficulty": it.difficulty,
                "url": leetcode_url(it.external_id or ""),
            }
            for it in recent_items
        ],
    }


def _topic_to_lc_slug(name: str) -> str:
    return name.strip().lower().replace("(", "").replace(")", "").replace(" ", "-")


def recommend_leetcode_problems(
    db: Session,
    *,
    limit: int = 6,
    client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    """Recommend unsolved LeetCode problems from mistake/weak topics and least-covered topics."""
    solved_slugs = set(
        db.scalars(
            select(Item.external_id)
            .join(Attempt, Attempt.item_id == Item.id)
            .where(Item.source == "leetcode", Attempt.verdict == "OK")
        )
    )

    # 1. Topics with mistakes or high weakness
    mistake_topics = db.execute(
        select(Topic.name, func.count(Mistake.id))
        .join(ItemTopic, ItemTopic.topic_id == Topic.id)
        .join(Mistake, Mistake.item_id == ItemTopic.item_id)
        .group_by(Topic.name)
        .order_by(func.count(Mistake.id).desc())
        .limit(3)
    ).all()

    weak = get_weak_topics(db, domain="cp", limit=4)

    # 2. Least covered core LeetCode topics
    lc_counts = dict(
        db.execute(
            select(Topic.name, func.count(ItemTopic.item_id))
            .join(ItemTopic, ItemTopic.topic_id == Topic.id)
            .join(Item, Item.id == ItemTopic.item_id)
            .where(Item.source == "leetcode")
            .group_by(Topic.name)
        ).all()
    )

    targets: list[tuple[str, str, str]] = []  # (display_name, lc_tag_slug, reason)
    seen_slugs: set[str] = set()

    for name, cnt in mistake_topics:
        slug = _topic_to_lc_slug(name)
        if slug not in seen_slugs:
            seen_slugs.add(slug)
            targets.append((name, slug, f"{cnt} logged mistake(s)"))

    for w in weak:
        if w.weakness >= 0.52:
            slug = _topic_to_lc_slug(w.topic_name)
            if slug not in seen_slugs:
                seen_slugs.add(slug)
                targets.append((w.topic_name, slug, f"weakness {w.weakness:.2f}"))

    least_covered = sorted(
        _CORE_LC_TOPICS,
        key=lambda pair: lc_counts.get(pair[0], 0),
    )
    for display, slug in least_covered:
        if slug not in seen_slugs:
            seen_slugs.add(slug)
            cnt = lc_counts.get(display, 0)
            targets.append((display, slug, f"less covered ({cnt} solved)"))
        if len(targets) >= 4:
            break

    recs: list[dict[str, Any]] = []
    seen_prob_slugs = set(solved_slugs)
    own = client is None
    http = client or httpx.Client(timeout=12.0)

    try:
        for display, tag_slug, reason in targets[:4]:
            if len(recs) >= limit:
                break
            candidates: list[tuple[str, str, str]] = []
            try:
                q_data = _graphql(
                    http,
                    _TAG_PROBLEMS_QUERY,
                    {
                        "categorySlug": "",
                        "limit": 12,
                        "skip": 0,
                        "filters": {"tags": [tag_slug]},
                    },
                )
                questions = (q_data.get("problemsetQuestionList") or {}).get("questions") or []
                for q in questions:
                    if not q.get("paidOnly") and q.get("titleSlug"):
                        candidates.append(
                            (str(q["title"]), str(q["titleSlug"]), str(q.get("difficulty") or "Medium"))
                        )
            except Exception:
                candidates = _FALLBACK_BY_TAG.get(tag_slug, [])

            if not candidates:
                candidates = _FALLBACK_BY_TAG.get(tag_slug, [])

            added_for_tag = 0
            for title, slug, diff in candidates:
                if slug in seen_prob_slugs:
                    continue
                seen_prob_slugs.add(slug)
                recs.append(
                    {
                        "title": title,
                        "slug": slug,
                        "difficulty": diff,
                        "topic": display,
                        "reason": reason,
                        "url": leetcode_url(slug),
                    }
                )
                added_for_tag += 1
                if added_for_tag >= 2 or len(recs) >= limit:
                    break
    finally:
        if own:
            http.close()

    return recs
