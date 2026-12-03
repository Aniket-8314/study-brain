from app.services.leetcode import difficulty_to_rating, leetcode_url


def test_leetcode_helpers():
    assert leetcode_url("two-sum") == "https://leetcode.com/problems/two-sum/"
    assert difficulty_to_rating("Easy") == 1000
    assert difficulty_to_rating("Medium") == 1400
    assert difficulty_to_rating("Hard") == 1800
    assert difficulty_to_rating(None) is None
