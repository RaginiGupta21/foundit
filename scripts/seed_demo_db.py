"""Fill the database with realistic DEMO data (flagged is_demo=1) for presentations.

    python scripts/seed_demo_db.py            # adds demo data
    python scripts/seed_demo_db.py --reset    # wipes the database first
    python scripts/seed_demo_db.py --if-empty # seeds only when there are no reports (used by the cloud start command)
Remove it before a real pilot:  python scripts/clear_demo.py
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from app import config
from app.db.database import Base, SessionLocal, engine, init_db
from app.db.models import utcnow
from app.db.models import Match
from app.services import claim_service, item_service, match_service

QA = {"Phone": ("What is on the lock screen?", "mountain"), "Wallet": ("What card is inside the wallet?", "library card"),
      "Keys": ("What is attached to the key ring?", "red tag"), "Bag": ("What is inside the front pocket?", "umbrella"),
      "Bottle": ("What sticker is on the bottle?", "cat"), "Earphones": ("What colour is the case?", "black"),
      "Clothing": ("What is in the pocket?", "tissue"), "Books/Stationery": ("What is written on the first page?", "name"),
      "ID/Documents": ("What is the department printed on it?", "computer science"), "Other": ("What mark is on it?", "scratch")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--if-empty", action="store_true", help="do nothing when the database already has reports (safe to run on every start)")
    ap.add_argument("--data", default=str(ROOT / "data/ground_truth/synthetic/items.csv"))
    ap.add_argument("--matched", type=int, default=30)
    a = ap.parse_args()
    if a.reset:
        Base.metadata.drop_all(engine)
    init_db()
    if a.if_empty:
        from app.db.models import Item
        with SessionLocal() as probe:
            if probe.query(Item).first() is not None:
                print("Database already has reports - skipping demo seed.")
                return
    rng = np.random.default_rng(7)
    df = pd.read_csv(a.data, dtype={"object_id": str}).fillna("")
    base = pd.to_datetime(df.event_date).max().date()
    shift = (date.today() - timedelta(days=1)) - base
    objs = sorted({o for o in df.object_id if o})[: a.matched]
    pick = df[df.object_id.isin(objs)]
    pick = pd.concat([pick, df[(df.object_id == "") & (df.kind == "lost")].head(8),
                      df[(df.object_id == "") & (df.kind == "found")].head(16)])
    with SessionLocal() as db:
        made = {}
        for r in pick.sort_values("event_date").itertuples():
            d = date.fromisoformat(str(r.event_date)[:10]) + shift
            created = datetime.combine(d, datetime.min.time()) + timedelta(hours=int(rng.integers(8, 21)), minutes=int(rng.integers(0, 60)))
            if created > utcnow():
                created = utcnow() - timedelta(hours=1)
            img = (Path(a.data).parent / r.image_path).read_bytes() if r.image_path and Path(a.data).parent.joinpath(r.image_path).exists() else None
            q, ans = QA[r.category]
            item, token, _ = item_service.create_item(
                db, kind=r.kind, title=r.title, description=r.description, category=r.category, zone_id=int(r.zone_id),
                event_date=d, color=r.color or None, brand=r.brand or None, reporter_name="Demo user",
                reporter_contact="demo@example.com", verification_question=q if r.kind == "found" else None,
                verification_answer=ans if r.kind == "found" else None, image_bytes=img, is_demo=True, now=created)
            made[r.item_id] = (item, token, r.object_id)
        match_service.recompute_all(db)

        # simulate the lifecycle of the matched objects
        by_obj = {}
        for iid, (it, tok, oid) in made.items():
            if oid:
                by_obj.setdefault(oid, {})[it.kind] = (it, tok)
        for k, (oid, pair) in enumerate(sorted(by_obj.items())):
            if "lost" not in pair or "found" not in pair:
                continue
            (lost, ltok), (found, _) = pair["lost"], pair["found"]
            t0 = max(lost.created_at, found.created_at) + timedelta(hours=int(rng.integers(2, 30)))
            if t0 > utcnow() - timedelta(hours=3):
                continue
            if k < 3:   # a wrong claimant is rejected first
                c0, _ = claim_service.create_claim(db, found_id=found.id, answer="not sure", contact="someone@example.com", now=t0)
                claim_service.decide(db, c0, "reject", t0 + timedelta(hours=1))
            if k >= 18:
                continue
            c, _ = claim_service.create_claim(db, found_id=found.id, answer=found.verification_answer, contact="owner@example.com",
                                              lost_id=lost.id, lost_token=ltok, now=t0 + timedelta(hours=2))
            if k < 12 or 15 <= k < 18:
                claim_service.decide(db, c, "approve", t0 + timedelta(hours=int(rng.integers(3, 26))))
                m = db.query(Match).filter_by(lost_id=lost.id, found_id=found.id).first()
                if m:
                    m.user_feedback = "good"
                    db.commit()
            if k < 12:
                claim_service.mark_returned(db, c, t0 + timedelta(hours=int(rng.integers(30, 90))))
        tokens = {}
        for kind in ("lost", "found"):
            it, tok, _ = next(v for v in made.values() if v[0].kind == kind and v[0].status == "open")
            tokens[kind] = {"id": it.id, "token": tok}
        config.ARTIFACT_DIR.mkdir(exist_ok=True)
        (config.ARTIFACT_DIR / "demo_tokens.json").write_text(json.dumps(tokens, indent=2))
        print(f"Seeded {len(made)} demo items. Owner-view demo tokens saved in artifacts/demo_tokens.json:")
        print(json.dumps(tokens, indent=2))


if __name__ == "__main__":
    main()
