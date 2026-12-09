"""Snapshot freshness: one definition of "stale" for the page, the server and the alert watcher.

The public page promises a five-minute refresh. A snapshot whose model time is more
than fifteen minutes old (three missed ticks) is stale, and a snapshot without a
readable model time is treated as stale too, because its age cannot be shown.
"""
from __future__ import annotations

from datetime import datetime, timezone

STALE_AFTER_SECONDS = 900


def parse_utc(value):
    """Parse an ISO 8601 time. Naive times are UTC. Returns None when unreadable."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def age_seconds(updated_utc, now):
    """Whole seconds since updated_utc, clamped at zero; None when the time is unreadable."""
    when = parse_utc(updated_utc)
    if when is None:
        return None
    return max(0, int((now - when).total_seconds()))


def format_age(seconds):
    """Short human age: 42 s, 14 min, 4 h 24 min, 2 d 3 h."""
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} h {minutes} min"
    days, hours = divmod(hours, 24)
    return f"{days} d {hours} h"


def banner_text(age, updated_utc):
    """The page banner and alert headline for a stale snapshot."""
    if age is None:
        return ("STALE: the model snapshot has no readable update time. "
                "The readings below are not current.")
    return (f"STALE: the model snapshot is {format_age(age)} old "
            f"(last model update {updated_utc}). The feed is interrupted; "
            "the readings below are not current.")


def assess(snapshot, now, threshold=STALE_AFTER_SECONDS):
    """Freshness of a snapshot at `now`: stale flag, age, and the banner when stale."""
    updated = snapshot.get("updated_utc") if isinstance(snapshot, dict) else None
    age = age_seconds(updated, now)
    stale = age is None or age > threshold
    return {
        "stale": stale,
        "age_seconds": age,
        "age_text": None if age is None else format_age(age),
        "threshold_seconds": threshold,
        "updated_utc": updated if isinstance(updated, str) else None,
        "checked_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "banner": banner_text(age, updated) if stale else None,
    }
