import pytest

from app.services.weakness import AttemptSample, compute_topic_weakness


def test_weakness_empty_returns_prior_midpoint():
    assert compute_topic_weakness([]) == 0.5


def test_weakness_recent_failures_score_higher_than_old_failures():
    recent = compute_topic_weakness(
        [AttemptSample(age_days=1, failed=True, problem_rating=1200)],
        your_rating=1200,
    )
    old = compute_topic_weakness(
        [AttemptSample(age_days=80, failed=True, problem_rating=1200)],
        your_rating=1200,
    )
    assert recent > old > 0.5


def test_weakness_hard_problem_failure_hurts_less_than_easy_problem_failure():
    hard_fail = compute_topic_weakness(
        [AttemptSample(age_days=1, failed=True, problem_rating=1800)],
        your_rating=1200,
    )
    easy_fail = compute_topic_weakness(
        [AttemptSample(age_days=1, failed=True, problem_rating=800)],
        your_rating=1200,
    )
    assert easy_fail > hard_fail


def test_weakness_all_passes_drops_below_half():
    score = compute_topic_weakness(
        [AttemptSample(age_days=i, failed=False, problem_rating=1200) for i in range(6)],
        your_rating=1200,
    )
    assert score < 0.25
