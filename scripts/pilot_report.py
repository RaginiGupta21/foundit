"""Pilot report: pulls the headline outcome metrics from the live database (excluding demo data).

    python scripts/pilot_report.py            -> prints + writes docs/PILOT_RESULTS.md
"""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.db.database import SessionLocal, init_db
from app.services import analytics_service as an

init_db()
with SessionLocal() as db:
    s = an.summary(db, include_demo=False)
    cats = an.by_category(db, include_demo=False)
    spots = an.hotspots(db, include_demo=False)

pct = lambda v: "n/a" if v is None else f"{v * 100:.0f}%"
num = lambda v, unit="": "n/a" if v is None else f"{v}{unit}"
lines = [f"# Pilot results (generated {datetime.now():%Y-%m-%d %H:%M})", "",
         "Demo data excluded. Fill the 'Baseline' column from your pre-pilot observation (notice board / WhatsApp).", "",
         "| Metric | Pilot | Baseline |", "|---|---|---|",
         f"| Lost reports | {s['lost']} | |", f"| Found reports | {s['found']} | |",
         f"| Recovery rate (lost reports matched or returned) | {pct(s['recovery_rate'])} | |",
         f"| Found items resolved | {pct(s['found_resolution_rate'])} | |",
         f"| Median hours, report -> match | {num(s['median_hours_to_match'], ' h')} | |",
         f"| Median hours, report -> returned | {num(s['median_hours_to_return'], ' h')} | |",
         f"| Claims (approved / rejected) | {s['claims_approved']} / {s['claims_rejected']} | |",
         f"| Suggestions rated 'good' | {pct(s['match_feedback_good_pct'])} (n={s['match_feedback_n']}) | |",
         f"| Confirmed returns where true item was in top-3 | {pct(s['hit_at_3_confirmed'])} (n={s['confirmed_with_rank_n']}) | |",
         f"| Confirmed returns where true item was rank 1 | {pct(s['hit_at_1_confirmed'])} | |",
         f"| Average satisfaction (1-5) | {num(s['avg_rating'])} (n={s['feedback_n']}) | |", "",
         "## Top locations", ""] + [f"- {h['zone']}: {h['total']} reports" for h in spots[:5]] + \
        ["", "## Categories", ""] + [f"- {c['category']}: {c['total']} reports, {c['resolved']} resolved" for c in cats]
text = "\n".join(lines)
(ROOT / "docs" / "PILOT_RESULTS.md").write_text(text, encoding="utf-8")
print(text)
