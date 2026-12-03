from app.services.codeforces import (
    normalize_problem,
    normalize_submission,
    problem_external_id,
    problem_url,
)


def test_problem_external_id_and_url():
    assert problem_external_id(1700, "A") == "1700A"
    assert problem_url("1700A") == "https://codeforces.com/problemset/problem/1700/A"
    assert problem_url("1950D1") == "https://codeforces.com/problemset/problem/1950/D1"


def test_normalize_problem():
    raw = {
        "contestId": 1700,
        "index": "B",
        "name": "Palindromic Numbers",
        "rating": 1100,
        "tags": ["constructive algorithms", "math"],
    }
    norm = normalize_problem(raw)
    assert norm["external_id"] == "1700B"
    assert norm["title"] == "1700B - Palindromic Numbers"
    assert norm["difficulty"] == 1100
    assert norm["tags"] == ["constructive algorithms", "math"]


def test_normalize_submission():
    raw = {
        "id": 99912345,
        "creationTimeSeconds": 1700000000,
        "verdict": "WRONG_ANSWER",
        "problem": {
            "contestId": 1800,
            "index": "C1",
            "name": "Powering the Hero",
            "rating": 1000,
            "tags": ["greedy", "data structures"],
        },
    }
    sub = normalize_submission(raw)
    assert sub is not None
    assert sub["external_sub_id"] == 99912345
    assert sub["verdict"] == "WRONG_ANSWER"
    assert sub["problem"]["external_id"] == "1800C1"
