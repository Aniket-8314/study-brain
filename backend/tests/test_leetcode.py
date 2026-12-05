from app.services.leetcode import (
    _topic_to_lc_slug,
    difficulty_to_rating,
    leetcode_url,
    parse_profile_stats,
)


def test_leetcode_helpers():
    assert leetcode_url("two-sum") == "https://leetcode.com/problems/two-sum/"
    assert _topic_to_lc_slug("Heap (Priority Queue)") == "heap-priority-queue"
    assert difficulty_to_rating("Easy") == 1000
    assert difficulty_to_rating("Medium") == 1400
    assert difficulty_to_rating("Hard") == 1800
    assert difficulty_to_rating(None) is None


def test_parse_profile_stats():
    raw = {
        "matchedUser": {
            "profile": {"ranking": 123456},
            "submitStatsGlobal": {
                "acSubmissionNum": [
                    {"difficulty": "All", "count": 150},
                    {"difficulty": "Easy", "count": 70},
                    {"difficulty": "Medium", "count": 65},
                    {"difficulty": "Hard", "count": 15},
                ]
            },
        }
    }
    stats = parse_profile_stats(raw)
    assert stats == {
        "ranking": 123456,
        "total_solved": 150,
        "easy_solved": 70,
        "medium_solved": 65,
        "hard_solved": 15,
    }
