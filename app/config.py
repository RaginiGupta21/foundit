"""Central configuration for FoundIt. Every tunable lives here."""
import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("FOUNDIT_DATA_DIR", BASE_DIR))

DATABASE_URL = os.getenv("FOUNDIT_DB_URL", f"sqlite:///{(DATA_DIR / 'foundit.db').as_posix()}")
UPLOAD_DIR = Path(os.getenv("FOUNDIT_UPLOAD_DIR", DATA_DIR / "uploads"))
ARTIFACT_DIR = Path(os.getenv("FOUNDIT_ARTIFACT_DIR", DATA_DIR / "artifacts"))
STATIC_DIR = BASE_DIR / "static"
ZONES_CSV = Path(os.getenv("FOUNDIT_ZONES_CSV", BASE_DIR / "data" / "campus_zones.csv"))

# ---- Upload / privacy ------------------------------------------------------
MAX_UPLOAD_MB = 5
MAX_IMAGE_SIDE = 1280
THUMB_SIDE = 360
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
ITEM_EXPIRY_DAYS = 90
MAX_REPORT_AGE_DAYS = 365          # event_date may not be older than this

# ---- Domain vocabulary -----------------------------------------------------
CATEGORIES = [
    "Phone", "Wallet", "Keys", "Bag", "ID/Documents",
    "Bottle", "Earphones", "Clothing", "Books/Stationery", "Other",
]
# Photos/details of these categories are never shown publicly or collected.
SENSITIVE_CATEGORIES = {"ID/Documents"}
RELATED_CATEGORIES = [
    {"Phone", "Earphones"}, {"Wallet", "ID/Documents"},
    {"Bag", "Clothing"}, {"Bag", "Books/Stationery"},
]
ACTIVE_STATUSES = ("open", "claim_pending")
ALL_STATUSES = ("open", "claim_pending", "matched", "returned", "closed", "expired")

# ---- Matching --------------------------------------------------------------
_DEFAULT_WEIGHTS = {"text": 0.35, "image": 0.25, "category": 0.15, "location": 0.15, "date": 0.10}


def _load_weights() -> dict:
    """Weights can be overridden with a JSON file (e.g. produced by scripts/evaluate.py)."""
    path = os.getenv("FOUNDIT_WEIGHTS_FILE")
    if path and Path(path).exists():
        w = json.loads(Path(path).read_text())
        w = {k: float(w.get(k, 0.0)) for k in _DEFAULT_WEIGHTS}
        total = sum(w.values())
        if total > 0:
            return {k: v / total for k, v in w.items()}
    return dict(_DEFAULT_WEIGHTS)


FUSION_WEIGHTS = _load_weights()
TAU_DATE_DAYS = 7.0          # date score decays with this time-constant
DATE_GRACE_DAYS = 1          # "found" may be dated 1 day before "lost" (imprecise memory)
TAU_LOCATION_M = 300.0       # location score decays with this distance-constant
IMAGE_CALIBRATION = (0.25, 0.65)   # raw image similarity -> [0,1] stretch (re-fit on real data)
IMAGE_PART_WEIGHTS = {"colour": 0.45, "texture": 0.10, "shape": 0.35, "hash": 0.10}
MIN_STORE_SCORE = 0.25       # matches below this are not stored
MIN_DISPLAY_SCORE = 0.45     # ...and not shown (chosen from the display-policy table in docs/EVALUATION_RESULTS.md; re-tune on real data)
MAX_MATCHES_PER_ITEM = 20
CONFIDENCE_HIGH = 0.70
CONFIDENCE_MEDIUM = 0.50

# ---- Security --------------------------------------------------------------
ADMIN_PASSWORD = os.getenv("FOUNDIT_ADMIN_PASSWORD", "change-me")
RATE_LIMIT_ENABLED = os.getenv("FOUNDIT_RATE_LIMIT", "1") == "1"
TRUST_PROXY = os.getenv("FOUNDIT_TRUST_PROXY", "0") == "1"   # set when behind Cloudflare/nginx
MAX_PENDING_CLAIMS_PER_ITEM = 5

for _d in (UPLOAD_DIR, ARTIFACT_DIR):
    _d.mkdir(parents=True, exist_ok=True)
