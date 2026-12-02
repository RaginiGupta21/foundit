"""Shared scoring pipeline - used by the web app AND by scripts/evaluate.py,
so evaluation numbers describe exactly what the product does."""
from dataclasses import dataclass
from datetime import date

import numpy as np

from app import config
from app.matching import context_sim, fusion, image_sim
from app.matching.text_sim import TextMatcher


@dataclass
class Record:
    id: int
    text: str
    category: str
    event_date: date
    xy: tuple[float, float] | None
    features: dict | None = None      # image features (None = no photo)


def signal_matrices(lost: list[Record], found: list[Record], matcher: TextMatcher) -> dict:
    """All pairwise signals as [len(lost), len(found)] matrices (NaN = signal unavailable)."""
    L, F = len(lost), len(found)
    sig = {
        "text": matcher.similarity([r.text for r in lost], [r.text for r in found]),
        "image": np.full((L, F), np.nan),
        "category": np.zeros((L, F)), "location": np.zeros((L, F)), "date": np.zeros((L, F)),
        "distance": np.full((L, F), np.nan), "days": np.zeros((L, F), dtype=int),
    }
    li = [i for i, r in enumerate(lost) if r.features is not None]
    fi = [j for j, r in enumerate(found) if r.features is not None]
    parts = {k: np.full((L, F), np.nan) for k in ("colour", "texture", "shape", "hash")}
    if li and fi:
        cmp = image_sim.compare_matrix([lost[i].features for i in li], [found[j].features for j in fi])
        sig["image"][np.ix_(li, fi)] = cmp["score"]
        for k in parts:
            parts[k][np.ix_(li, fi)] = cmp[k]
    sig["image_parts"] = parts
    for i, a in enumerate(lost):
        for j, b in enumerate(found):
            sig["category"][i, j] = context_sim.category_score(a.category, b.category)
            sig["date"][i, j] = context_sim.date_score(a.event_date, b.event_date)
            sig["days"][i, j] = (b.event_date - a.event_date).days
            d = context_sim.zone_distance(a.xy, b.xy)
            sig["distance"][i, j] = np.nan if d is None else d
            sig["location"][i, j] = context_sim.location_score(d)
    return sig


def total_matrix(sig: dict, weights: dict | None = None) -> np.ndarray:
    return fusion.fuse_arrays(sig, weights or config.FUSION_WEIGHTS)
