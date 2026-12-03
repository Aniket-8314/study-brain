from datetime import datetime, timezone
import pytest

from app.services.sm2 import next_due_at, sm2


def test_sm2_first_three_good_reviews():
    # First review (reps=0) with quality=4 -> interval=1, reps=1
    ease, interval, reps = sm2(ease=2.5, interval=0, reps=0, quality=4)
    assert interval == 1
    assert reps == 1
    assert ease == pytest.approx(2.5)

    # Second review (reps=1) with quality=4 -> interval=6, reps=2
    ease, interval, reps = sm2(ease=ease, interval=interval, reps=reps, quality=4)
    assert interval == 6
    assert reps == 2
    assert ease == pytest.approx(2.5)

    # Third review (reps=2) with quality=4 -> interval=round(6 * 2.5)=15, reps=3
    ease, interval, reps = sm2(ease=ease, interval=interval, reps=reps, quality=4)
    assert interval == 15
    assert reps == 3


def test_sm2_fail_resets_reps_and_interval():
    ease, interval, reps = sm2(ease=2.5, interval=15, reps=3, quality=1)
    assert reps == 0
    assert interval == 1
    assert ease < 2.5


def test_sm2_ease_floor_is_1_3():
    ease = 1.35
    for _ in range(5):
        ease, _, _ = sm2(ease=ease, interval=1, reps=0, quality=0)
    assert ease == pytest.approx(1.3)


def test_sm2_invalid_quality_raises():
    with pytest.raises(ValueError):
        sm2(ease=2.5, interval=1, reps=0, quality=6)
    with pytest.raises(ValueError):
        sm2(ease=2.5, interval=1, reps=0, quality=-1)


def test_next_due_at_adds_days():
    now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    due = next_due_at(6, now=now)
    assert due == datetime(2026, 1, 7, 12, 0, tzinfo=timezone.utc)
