from datetime import datetime, timedelta, timezone


def sm2(
    ease: float,
    interval: int,
    reps: int,
    quality: int,
) -> tuple[float, int, int]:
    """Compute the next SM-2 spaced-repetition state.

    Args:
        ease: Current ease factor (minimum 1.3, default 2.5).
        interval: Current interval in days.
        reps: Consecutive successful repetitions so far.
        quality: Recall grade from 0 to 5 (0-2 = forgot, 3 = hard, 4 = good, 5 = easy).

    Returns:
        Updated (ease, interval, reps).
    """
    if not 0 <= quality <= 5:
        raise ValueError(f"quality must be between 0 and 5, got {quality}")

    if quality < 3:
        reps = 0
        interval = 1
    else:
        if reps == 0:
            interval = 1
        elif reps == 1:
            interval = 6
        else:
            interval = round(interval * ease)
        reps += 1

    ease = max(1.3, ease + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    return ease, interval, reps


def next_due_at(interval_days: int, now: datetime | None = None) -> datetime:
    """Return the UTC timestamp for the next review."""
    base = now or datetime.now(timezone.utc)
    return base + timedelta(days=interval_days)
