"""Business rules for lost/found reports."""
import hashlib
import hmac
import secrets
import uuid
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import and_, func, or_, select

from app import config
from app.db.models import Item, StatusEvent, Zone, utcnow
from app.errors import DomainError
from app.matching.image_features import extract_features, features_to_json
from app.services import privacy


# ---- tokens -----------------------------------------------------------------
def new_token() -> str:
    return secrets.token_urlsafe(16)


def hash_token(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


def verify_token(item: Item, token: Optional[str]) -> bool:
    return bool(token) and hmac.compare_digest(item.manage_token_hash, hash_token(token))


def require_owner(item: Item, token: Optional[str]):
    if not verify_token(item, token):
        raise DomainError("Invalid or missing manage token.", 403)


# ---- helpers ------------------------------------------------------------------
def item_text(item: Item) -> str:
    """The text the matcher sees (always the REAL details, even for sensitive items)."""
    return " ".join(filter(None, [item.title, item.title, item.description, item.color, item.brand]))


def set_status(db, item: Item, new_status: str, now=None):
    now = now or utcnow()
    if item.status == new_status:
        return
    db.add(StatusEvent(item_id=item.id, from_status=item.status, to_status=new_status, timestamp=now))
    item.status = new_status
    item.updated_at = now


def get_item_or_404(db, item_id: int) -> Item:
    item = db.get(Item, item_id)
    if not item:
        raise DomainError("Item not found.", 404)
    return item


def _clean(s: Optional[str], max_len: int) -> Optional[str]:
    s = (s or "").strip()
    return s[:max_len] if s else None


# ---- presentation -------------------------------------------------------------
def to_dict(item: Item, owner_token: Optional[str] = None) -> dict:
    """Public view by default; the full view if the caller proves ownership."""
    owner = verify_token(item, owner_token)
    sensitive = privacy.is_sensitive(item.category)
    hide = sensitive and not owner
    if hide:
        title, desc = privacy.redact_public(item.title, item.description)
    else:
        title, desc = item.title, item.description
    has_image = bool(item.image_file) and not hide
    q = f"&token={owner_token}" if owner else ""
    d = {
        "id": item.id, "kind": item.kind, "title": title, "description": desc,
        "category": item.category,
        "color": None if hide else item.color, "brand": None if hide else item.brand,
        "zone_id": item.zone_id, "zone_name": item.zone.name if item.zone else None,
        "event_date": item.event_date.isoformat(), "status": item.status,
        "created_at": item.created_at.isoformat(), "expires_at": item.expires_at.isoformat(),
        "has_image": has_image,
        "image_url": f"/api/items/{item.id}/image?x=1{q}" if has_image else None,
        "thumb_url": f"/api/items/{item.id}/image?thumb=1{q}" if has_image else None,
        "sensitive": sensitive, "is_demo": item.is_demo,
        "verification_question": item.verification_question if item.kind == "found" else None,
        "is_owner": owner,
    }
    if owner:
        d.update({"reporter_name": item.reporter_name, "reporter_contact": item.reporter_contact,
                  "verification_answer": item.verification_answer})
    return d


# ---- create -------------------------------------------------------------------
def create_item(db, *, kind, title, description, category, zone_id, event_date: date,
                color=None, brand=None, reporter_name=None, reporter_contact=None,
                verification_question=None, verification_answer=None,
                image_bytes: Optional[bytes] = None, is_demo=False, now=None):
    now = now or utcnow()
    kind = (kind or "").strip().lower()
    if kind not in ("lost", "found"):
        raise DomainError("kind must be 'lost' or 'found'.")
    title = (title or "").strip()
    if not 3 <= len(title) <= 80:
        raise DomainError("Title must be 3-80 characters.")
    description = (description or "").strip()
    if len(description) > 1000:
        raise DomainError("Description is too long (max 1000 characters).")
    if category not in config.CATEGORIES:
        raise DomainError("Unknown category.")
    if not db.get(Zone, zone_id):
        raise DomainError("Unknown location.")
    today = now.date()
    if event_date > today:
        raise DomainError("The date cannot be in the future.")
    if not is_demo and event_date < today - timedelta(days=config.MAX_REPORT_AGE_DAYS):
        raise DomainError("The date is too far in the past.")

    reporter_contact = _clean(reporter_contact, 120)
    vq, va = _clean(verification_question, 200), _clean(verification_answer, 200)
    if kind == "found":
        if not reporter_contact or len(reporter_contact) < 3:
            raise DomainError("Please give a contact or hand-over point (shown only to the verified owner).")
        if not vq or len(vq) < 5:
            raise DomainError("Add a verification question only the real owner could answer.")
        if not va or len(va) < 2:
            raise DomainError("Add the correct answer to your verification question.")
    else:
        vq = va = None

    token = new_token()
    image_file = features_json = None
    image_ignored = False
    if image_bytes:
        if privacy.is_sensitive(category):
            image_ignored = True            # never store photos of IDs / documents
        else:
            full, thumb, pil = privacy.process_image(image_bytes)
            stem = uuid.uuid4().hex
            (config.UPLOAD_DIR / f"{stem}.jpg").write_bytes(full)
            (config.UPLOAD_DIR / f"{stem}_t.jpg").write_bytes(thumb)
            image_file = f"{stem}.jpg"
            features_json = features_to_json(extract_features(pil))

    item = Item(kind=kind, title=title, description=description, category=category,
                color=_clean(color, 30), brand=_clean(brand, 40), zone_id=zone_id,
                event_date=event_date, image_file=image_file, image_features=features_json,
                status="open", reporter_name=_clean(reporter_name, 60),
                reporter_contact=reporter_contact, manage_token_hash=hash_token(token),
                verification_question=vq, verification_answer=va, is_demo=is_demo,
                created_at=now, updated_at=now, expires_at=privacy.default_expiry(now))
    db.add(item)
    db.flush()
    db.add(StatusEvent(item_id=item.id, from_status=None, to_status="open", timestamp=now))
    db.commit()
    return item, token, image_ignored


# ---- list / search -------------------------------------------------------------
def list_items(db, *, kind=None, category=None, zone_id=None, status="active",
               date_from=None, date_to=None, q=None, practice="all", limit=24, offset=0):
    conds = []
    if kind in ("lost", "found"):
        conds.append(Item.kind == kind)
    if category:
        conds.append(Item.category == category)
    if zone_id:
        conds.append(Item.zone_id == zone_id)
    if status == "active":
        conds.append(Item.status.in_(config.ACTIVE_STATUSES))
    elif status and status != "all":
        conds.append(Item.status == status)
    if practice == "hide":
        conds.append(Item.is_demo.is_(False))
    elif practice == "only":
        conds.append(Item.is_demo.is_(True))
    if date_from:
        conds.append(Item.event_date >= date_from)
    if date_to:
        conds.append(Item.event_date <= date_to)
    if q and q.strip():
        for w in q.strip().lower().split()[:6]:
            like = f"%{w}%"
            conds.append(or_(func.lower(Item.title).like(like), func.lower(Item.description).like(like),
                             func.lower(func.coalesce(Item.brand, "")).like(like),
                             func.lower(func.coalesce(Item.color, "")).like(like),
                             func.lower(Item.category).like(like)))
        conds.append(Item.category.notin_(config.SENSITIVE_CATEGORIES))   # no search oracle on hidden details
    where = and_(*conds) if conds else True
    total = db.scalar(select(func.count()).select_from(Item).where(where))
    rows = db.scalars(select(Item).where(where).order_by(Item.created_at.desc(), Item.id.desc())
                      .limit(min(limit, 100)).offset(offset)).all()
    return total, rows


# ---- manage --------------------------------------------------------------------
EDITABLE = {"title": 80, "description": 1000, "color": 30, "brand": 40, "reporter_name": 60,
            "reporter_contact": 120, "verification_question": 200, "verification_answer": 200}


def update_item(db, item: Item, changes: dict):
    if item.status not in config.ACTIVE_STATUSES:
        raise DomainError("This report can no longer be edited.", 409)
    for k, v in changes.items():
        if v is None:
            continue
        if k in EDITABLE:
            v = v.strip()
            if k == "title" and not 3 <= len(v) <= 80:
                raise DomainError("Title must be 3-80 characters.")
            setattr(item, k, v[:EDITABLE[k]] or None)
        elif k == "zone_id":
            if not db.get(Zone, v):
                raise DomainError("Unknown location.")
            item.zone_id = v
        elif k == "event_date":
            if v > utcnow().date():
                raise DomainError("The date cannot be in the future.")
            item.event_date = v
    item.updated_at = utcnow()
    db.commit()


def delete_item(db, item: Item):
    """'Delete my report' - removes the row (cascades) and the image files."""
    if item.image_file:
        for name in (item.image_file, item.image_file.replace(".jpg", "_t.jpg")):
            p = config.UPLOAD_DIR / name
            if p.exists():
                p.unlink()
    db.delete(item)
    db.commit()
