"""Fusion of the five signals into one explainable score."""
import numpy as np

from app import config

SIGNALS = ("text", "image", "category", "location", "date")


def fuse_arrays(sig: dict, weights: dict | None = None) -> np.ndarray:
    """Weighted mean of the available signals. NaN = signal missing (e.g. no photo);
    its weight is dropped and the others are renormalised."""
    w = weights or config.FUSION_WEIGHTS
    num, den = 0.0, 0.0
    for k in SIGNALS:
        s = np.asarray(sig[k], dtype=float)
        ok = ~np.isnan(s)
        num = num + w.get(k, 0.0) * np.where(ok, s, 0.0)
        den = den + w.get(k, 0.0) * ok
    den = np.asarray(den, dtype=float)
    return np.divide(num, den, out=np.zeros(np.shape(den)), where=den > 0)


def fuse(signals: dict, weights: dict | None = None) -> float:
    arr = {k: np.array(np.nan if signals.get(k) is None else signals[k], dtype=float) for k in SIGNALS}
    return float(fuse_arrays(arr, weights))


def effective_weights(signals: dict, weights: dict | None = None) -> dict:
    w = weights or config.FUSION_WEIGHTS
    used = {k: w.get(k, 0.0) for k in SIGNALS if signals.get(k) is not None}
    tot = sum(used.values()) or 1.0
    return {k: round(v / tot, 4) for k, v in used.items()}


def confidence(score: float) -> str:
    if score >= config.CONFIDENCE_HIGH:
        return "high"
    if score >= config.CONFIDENCE_MEDIUM:
        return "medium"
    return "low"


def build_reasons(*, shared: list[str], cat_a: str, cat_b: str, cat_score: float,
                  distance_m: float | None, days: int, date_ok: bool,
                  image: dict | None, dominant: tuple[str, str] | None) -> list[str]:
    """Plain-language reasons shown on the match card (the 'explainable' part)."""
    r: list[str] = []
    if shared:
        r.append("Descriptions share: " + ", ".join(shared))
    if cat_a == cat_b and cat_a != "Other":
        r.append(f"Same category ({cat_a})")
    elif cat_a == cat_b:
        r.append("Both filed under the broad 'Other' category")
    elif "Other" in (cat_a, cat_b):
        r.append("One report uses the broad 'Other' category")
    elif cat_score > 0:
        r.append(f"Related categories ({cat_a} / {cat_b})")
    else:
        r.append(f"Different categories ({cat_a} vs {cat_b})")
    if distance_m is not None:
        r.append("Same place" if distance_m < 1 else f"About {int(round(distance_m, -1))} m apart")
    if not date_ok:
        r.append("Found before it was lost - unlikely")
    elif days <= 0:
        r.append("Reported on the same day")
    else:
        r.append(f"Found {days} day{'s' if days != 1 else ''} after it was lost")
    if image is not None:
        if dominant and dominant[0] and dominant[0] == dominant[1]:
            r.append(f"Both photos are mostly {dominant[0]}")
        if image["score"] >= 0.6:
            r.append("Photos look alike")
        elif image["score"] < 0.2:
            r.append("Photos look different")
    return r
