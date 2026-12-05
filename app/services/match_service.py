"""Orchestrates matching: loads items, scores pairs with the shared pipeline, stores results."""
import json

import numpy as np
from sqlalchemy import select

from app import config
from app.db.models import Item, Match, Zone, utcnow
from app.matching import fusion
from app.matching.image_features import features_from_json
from app.matching.pipeline import Record, signal_matrices, total_matrix
from app.matching.text_sim import TextMatcher, shared_terms
from app.services import item_service


def _record(item: Item, zones: dict) -> Record:
    z = zones.get(item.zone_id)
    return Record(id=item.id, text=item_service.item_text(item), category=item.category,
                  event_date=item.event_date, xy=(z.x, z.y) if z else None,
                  features=features_from_json(item.image_features) if item.image_features else None)


def _score(lost_items: list[Item], found_items: list[Item], corpus_items: list[Item], zones: dict):
    matcher = TextMatcher().fit([item_service.item_text(i) for i in corpus_items])
    lr = [_record(i, zones) for i in lost_items]
    fr = [_record(i, zones) for i in found_items]
    sig = signal_matrices(lr, fr, matcher)
    return lr, fr, sig, total_matrix(sig)


def _pair_payload(i, j, lr, fr, sig, total) -> dict:
    s = {k: (None if np.isnan(sig[k][i, j]) else float(sig[k][i, j]))
         for k in ("text", "image", "category", "location", "date")}
    dist = None if np.isnan(sig["distance"][i, j]) else float(sig["distance"][i, j])
    days = int(sig["days"][i, j])
    image_parts = None
    if s["image"] is not None:
        image_parts = {k: float(sig["image_parts"][k][i, j]) for k in ("colour", "texture", "shape", "hash")}
        image_parts["score"] = s["image"]
    dom = None
    if lr[i].features and fr[j].features:
        dom = (lr[i].features.get("dominant"), fr[j].features.get("dominant"))
    reasons = fusion.build_reasons(
        shared=shared_terms(lr[i].text, fr[j].text), cat_a=lr[i].category, cat_b=fr[j].category,
        cat_score=s["category"], distance_m=dist, days=days, date_ok=s["date"] > 0,
        image=image_parts, dominant=dom)
    return {"signals": s, "total": float(total[i, j]), "reasons": reasons,
            "weights_used": fusion.effective_weights(s), "distance_m": dist, "days": days,
            "image_parts": image_parts}


def compute_matches_for_item(db, item_id: int) -> int:
    """Score `item` against all active items of the opposite kind and store the best."""
    item = db.get(Item, item_id)
    if not item or item.status not in config.ACTIVE_STATUSES:
        return 0
    opposite = "found" if item.kind == "lost" else "lost"
    cands = db.scalars(select(Item).where(Item.kind == opposite, Item.id != item.id, Item.is_demo == item.is_demo,
                                          Item.status.in_(config.ACTIVE_STATUSES))).all()
    if not cands:
        return 0
    corpus = db.scalars(select(Item)).all()
    zones = {z.id: z for z in db.scalars(select(Zone)).all()}
    lost_items, found_items = ([item], cands) if item.kind == "lost" else (cands, [item])
    lr, fr, sig, total = _score(lost_items, found_items, corpus, zones)

    pairs = [(i, j) for i in range(len(lr)) for j in range(len(fr)) if total[i, j] >= config.MIN_STORE_SCORE]
    pairs.sort(key=lambda p: -total[p])
    pairs = pairs[:config.MAX_MATCHES_PER_ITEM]
    affected_lost = set()
    for i, j in pairs:
        p = _pair_payload(i, j, lr, fr, sig, total)
        lost_id, found_id = lr[i].id, fr[j].id
        affected_lost.add(lost_id)
        m = db.scalar(select(Match).where(Match.lost_id == lost_id, Match.found_id == found_id))
        if m is None:
            m = Match(lost_id=lost_id, found_id=found_id)
            db.add(m)
        s = p["signals"]
        m.score_total, m.score_text, m.score_image = p["total"], s["text"], s["image"]
        m.score_category, m.score_date, m.score_location = s["category"], s["date"], s["location"]
        m.details = json.dumps({k: p[k] for k in ("reasons", "weights_used", "distance_m", "days", "image_parts")})
        m.computed_at = utcnow()
    db.flush()
    _refresh_ranks(db, affected_lost or ({item.id} if item.kind == "lost" else set()))
    db.commit()
    return len(pairs)


def _refresh_ranks(db, lost_ids):
    for lid in lost_ids:
        rows = db.scalars(select(Match).where(Match.lost_id == lid).order_by(Match.score_total.desc())).all()
        for r, m in enumerate(rows, start=1):
            m.rank_for_lost = r


def recompute_all(db) -> int:
    """Rebuild every match from scratch (admin tool / after changing weights).
    Real reports and practice/demo reports are matched in separate pools."""
    db.query(Match).delete()
    db.commit()
    corpus = db.scalars(select(Item)).all()
    zones = {z.id: z for z in db.scalars(select(Zone)).all()}
    n = 0
    for pool in (False, True):
        lost = db.scalars(select(Item).where(Item.kind == "lost", Item.is_demo == pool, Item.status.in_(config.ACTIVE_STATUSES))).all()
        found = db.scalars(select(Item).where(Item.kind == "found", Item.is_demo == pool, Item.status.in_(config.ACTIVE_STATUSES))).all()
        if not lost or not found:
            continue
        lr, fr, sig, total = _score(lost, found, corpus, zones)
        for i in range(len(lr)):
            order = np.argsort(-total[i])[:config.MAX_MATCHES_PER_ITEM]
            for j in order:
                if total[i, j] < config.MIN_STORE_SCORE:
                    continue
                p = _pair_payload(i, int(j), lr, fr, sig, total)
                s = p["signals"]
                db.add(Match(lost_id=lr[i].id, found_id=fr[int(j)].id, score_total=p["total"],
                             score_text=s["text"], score_image=s["image"], score_category=s["category"],
                             score_date=s["date"], score_location=s["location"],
                             details=json.dumps({k: p[k] for k in ("reasons", "weights_used", "distance_m", "days", "image_parts")})))
                n += 1
        db.flush()
        _refresh_ranks(db, {r.id for r in lr})
    db.commit()
    return n


def get_matches(db, item: Item, owner_token=None, limit=10) -> list[dict]:
    """Ranked matches for an item (other side only; hidden if the other item is no longer active)."""
    if item.kind == "lost":
        q = select(Match, Item).join(Item, Item.id == Match.found_id).where(Match.lost_id == item.id)
    else:
        q = select(Match, Item).join(Item, Item.id == Match.lost_id).where(Match.found_id == item.id)
    q = q.where(Item.status.in_(config.ACTIVE_STATUSES), Match.score_total >= config.MIN_DISPLAY_SCORE) \
         .order_by(Match.score_total.desc()).limit(limit)
    out = []
    for rank, (m, other) in enumerate(db.execute(q).all(), start=1):
        det = json.loads(m.details or "{}")
        out.append({
            "match_id": m.id, "rank": rank, "score_total": round(m.score_total, 4),
            "confidence": fusion.confidence(m.score_total),
            "breakdown": {"text": m.score_text, "image": m.score_image, "category": m.score_category,
                          "location": m.score_location, "date": m.score_date},
            "weights_used": det.get("weights_used", {}),
            "reasons": det.get("reasons", []), "feedback": m.user_feedback,
            "other": item_service.to_dict(other),
        })
    return out
