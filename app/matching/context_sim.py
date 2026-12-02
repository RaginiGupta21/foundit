"""Contextual signals: category, date, location. Each returns a score in [0, 1]."""
import math
from datetime import date

from app import config


def category_score(a: str, b: str) -> float:
    if a == b and a != "Other":
        return 1.0
    if a == b:                      # both "Other": weak evidence
        return 0.5
    if {a, b} in config.RELATED_CATEGORIES:
        return 0.5
    if "Other" in (a, b):           # unknown category could be anything
        return 0.3
    return 0.0


def date_score(lost_date: date, found_date: date,
               tau: float = config.TAU_DATE_DAYS, grace: int = config.DATE_GRACE_DAYS) -> float:
    """An item cannot be found before it was lost (grace of `grace` days for fuzzy memory).
    After that the score decays exponentially with the gap in days."""
    delta = (found_date - lost_date).days
    if delta < -grace:
        return 0.0
    return math.exp(-max(delta, 0) / tau)


def zone_distance(xy_a: tuple[float, float] | None, xy_b: tuple[float, float] | None) -> float | None:
    if xy_a is None or xy_b is None:
        return None
    return math.hypot(xy_a[0] - xy_b[0], xy_a[1] - xy_b[1])


def location_score(distance_m: float | None, tau: float = config.TAU_LOCATION_M) -> float:
    if distance_m is None:
        return 0.0
    return math.exp(-distance_m / tau)
