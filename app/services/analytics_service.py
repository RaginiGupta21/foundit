"""Analytics with pandas - feeds the dashboard and the pilot report."""
import pandas as pd
from sqlalchemy import select

from app.db.models import Claim, Feedback, Item, Match, StatusEvent, Zone

RESOLVED = ("matched", "returned")


def _items_df(db, include_demo=True) -> pd.DataFrame:
    rows = db.scalars(select(Item)).all()
    df = pd.DataFrame([{"id": r.id, "kind": r.kind, "category": r.category, "zone_id": r.zone_id,
                        "status": r.status, "event_date": pd.Timestamp(r.event_date),
                        "created_at": pd.Timestamp(r.created_at), "is_demo": r.is_demo} for r in rows],
                      columns=["id", "kind", "category", "zone_id", "status", "event_date", "created_at", "is_demo"])
    return df if include_demo else df[~df["is_demo"]]


def _median_hours(db, df: pd.DataFrame, to_status) -> float | None:
    ev = pd.DataFrame([{"item_id": e.item_id, "to": e.to_status, "ts": pd.Timestamp(e.timestamp)}
                       for e in db.scalars(select(StatusEvent)).all()], columns=["item_id", "to", "ts"])
    if ev.empty or df.empty:
        return None
    first = ev[ev["to"].isin(to_status)].groupby("item_id")["ts"].min()
    merged = df.set_index("id").join(first.rename("ts"), how="inner")
    if merged.empty:
        return None
    hours = (merged["ts"] - merged["created_at"]).dt.total_seconds() / 3600
    return round(float(hours.clip(lower=0).median()), 1)


def summary(db, include_demo=True) -> dict:
    df = _items_df(db, include_demo)
    ids = set(df["id"]) if not df.empty else set()
    lost, found = df[df.kind == "lost"], df[df.kind == "found"]
    n_lost, n_found = len(lost), len(found)
    res = lambda d: int(d["status"].isin(RESOLVED).sum())
    claims = [c for c in db.scalars(select(Claim)).all() if c.found_id in ids]
    approved = [c for c in claims if c.status == "approved"]
    # ranking quality in the real world: where did the confirmed pair sit in the lost item's list?
    ranks = []
    for c in approved:
        if c.lost_id:
            m = db.scalar(select(Match).where(Match.lost_id == c.lost_id, Match.found_id == c.found_id))
            ranks.append(m.rank_for_lost if m and m.rank_for_lost else None)
    known = [r for r in ranks if r]
    fb = [m.user_feedback for m in db.scalars(select(Match)).all() if m.user_feedback and m.lost_id in ids]
    ratings = [f.rating for f in db.scalars(select(Feedback)).all()]
    tops = [m.score_total for m in db.scalars(select(Match).where(Match.rank_for_lost == 1)).all() if m.lost_id in ids]
    return {
        "total_items": len(df), "demo_items": int(df["is_demo"].sum()) if len(df) else 0, "lost": n_lost, "found": n_found,
        "active": int(df["status"].isin(("open", "claim_pending")).sum()) if len(df) else 0,
        "matched": int((df.status == "matched").sum()) if len(df) else 0,
        "returned": int((df.status == "returned").sum()) if len(df) else 0,
        "recovery_rate": round(res(lost) / n_lost, 3) if n_lost else None,
        "found_resolution_rate": round(res(found) / n_found, 3) if n_found else None,
        "median_hours_to_match": _median_hours(db, df, ("matched", "returned")),
        "median_hours_to_return": _median_hours(db, df, ("returned",)),
        "claims_total": len(claims), "claims_approved": len(approved),
        "claims_rejected": sum(c.status == "rejected" for c in claims),
        "claim_approval_rate": round(len(approved) / len(claims), 3) if claims else None,
        "match_feedback_good_pct": round(fb.count("good") / len(fb), 3) if fb else None,
        "match_feedback_n": len(fb),
        "hit_at_3_confirmed": round(sum(r <= 3 for r in known) / len(known), 3) if known else None,
        "hit_at_1_confirmed": round(sum(r == 1 for r in known) / len(known), 3) if known else None,
        "confirmed_with_rank_n": len(known),
        "avg_top_match_score": round(sum(tops) / len(tops), 3) if tops else None,
        "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "feedback_n": len(ratings),
    }


def timeseries(db, days=60, include_demo=True) -> list[dict]:
    df = _items_df(db, include_demo)
    end = pd.Timestamp.utcnow().tz_localize(None).normalize()
    idx = pd.date_range(end - pd.Timedelta(days=days - 1), end, freq="D")
    out = pd.DataFrame(index=idx)
    if df.empty:
        out["lost"] = out["found"] = 0
    else:
        df["day"] = df["created_at"].dt.normalize()
        counts = df.groupby(["day", "kind"]).size().unstack(fill_value=0)
        for k in ("lost", "found"):
            out[k] = counts[k].reindex(idx, fill_value=0) if k in counts else 0
    out["cumulative_lost"] = out["lost"].cumsum()
    out["cumulative_found"] = out["found"].cumsum()
    return [{"date": d.strftime("%Y-%m-%d"), **{k: int(v) for k, v in r.items()}} for d, r in out.iterrows()]


def by_category(db, include_demo=True) -> list[dict]:
    df = _items_df(db, include_demo)
    if df.empty:
        return []
    df["resolved"] = df["status"].isin(RESOLVED)
    g = df.groupby("category").agg(lost=("kind", lambda s: int((s == "lost").sum())),
                                   found=("kind", lambda s: int((s == "found").sum())),
                                   resolved=("resolved", "sum")).reset_index()
    g["total"] = g["lost"] + g["found"]
    return g.sort_values("total", ascending=False).astype({"resolved": int}).to_dict("records")


def hotspots(db, include_demo=True) -> list[dict]:
    df = _items_df(db, include_demo)
    zones = {z.id: z for z in db.scalars(select(Zone)).all()}
    if df.empty:
        return []
    g = df.groupby(["zone_id", "kind"]).size().unstack(fill_value=0).reset_index()
    out = []
    for _, r in g.iterrows():
        z = zones.get(int(r["zone_id"]))
        lo, fo = int(r.get("lost", 0)), int(r.get("found", 0))
        out.append({"zone": z.name, "x": z.x, "y": z.y, "lost": lo, "found": fo, "total": lo + fo})
    return sorted(out, key=lambda d: -d["total"])


def match_quality(db, include_demo=True) -> dict:
    tops = [m.score_total for m in db.scalars(select(Match).where(Match.rank_for_lost == 1)).all()]
    bins = [0] * 10
    for s in tops:
        bins[min(int(s * 10), 9)] += 1
    fb = [m.user_feedback for m in db.scalars(select(Match)).all() if m.user_feedback]
    return {"top_score_histogram": bins, "feedback_good": fb.count("good"), "feedback_bad": fb.count("bad"),
            "matches_total": db.query(Match).count()}
