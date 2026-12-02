"""Admin tools (password in X-Admin-Password). Admin never sees contact details or secret answers."""
import io
import zipfile
from datetime import timedelta

import pandas as pd
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import config
from app.db.database import get_db
from app.db.models import Claim, Feedback, Flag, Item, Match, StatusEvent, utcnow
from app.deps import require_admin
from app.errors import DomainError
from app.schemas import AdminStatus
from app.services import item_service as svc, match_service, privacy

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/ping")
def ping():
    return {"ok": True, "default_password": config.ADMIN_PASSWORD == "change-me"}


@router.get("/items")
def items(db: Session = Depends(get_db), flagged_only: bool = False, limit: int = 100, offset: int = 0):
    flags = dict(db.execute(select(Flag.item_id, func.count()).group_by(Flag.item_id)).all())
    rows = db.scalars(select(Item).order_by(Item.created_at.desc())).all()
    out = []
    for r in rows:
        n = flags.get(r.id, 0)
        if flagged_only and not n:
            continue
        out.append({"id": r.id, "kind": r.kind, "title": r.title, "description": r.description,
                    "category": r.category, "status": r.status, "zone": r.zone.name, "is_demo": r.is_demo,
                    "created_at": r.created_at.isoformat(), "flags": n})
    return {"total": len(out), "items": out[offset:offset + limit]}


@router.get("/flags")
def flags(db: Session = Depends(get_db)):
    return [{"id": f.id, "item_id": f.item_id, "reason": f.reason, "created_at": f.created_at.isoformat()}
            for f in db.scalars(select(Flag).order_by(Flag.created_at.desc())).all()]


@router.post("/items/{item_id}/status")
def set_status(item_id: int, body: AdminStatus, db: Session = Depends(get_db)):
    item = svc.get_item_or_404(db, item_id)
    svc.set_status(db, item, body.status)
    db.commit()
    return {"id": item.id, "status": item.status}


@router.delete("/items/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    svc.delete_item(db, svc.get_item_or_404(db, item_id))
    return {"deleted": True}


@router.post("/recompute")
def recompute(db: Session = Depends(get_db)):
    return {"matches": match_service.recompute_all(db)}


@router.post("/expire")
def expire(db: Session = Depends(get_db)):
    return {"expired": privacy.expire_old_items(db)}


@router.post("/purge")
def purge(db: Session = Depends(get_db), demo: bool = False, older_than_days: int = 0, finished: bool = False):
    """Delete demo data, old reports, and/or all finished (returned/closed/expired) reports."""
    q = select(Item)
    conds = []
    if demo:
        conds.append(Item.is_demo.is_(True))
    if older_than_days > 0:
        conds.append(Item.created_at < utcnow() - timedelta(days=older_than_days))
    if finished:
        conds.append(Item.status.in_(("returned", "closed", "expired")))
    if not conds:
        raise DomainError("Choose at least one purge criterion.")
    from sqlalchemy import or_
    victims = db.scalars(q.where(or_(*conds))).all()
    for v in victims:
        svc.delete_item(db, v)
    return {"deleted": len(victims)}


@router.get("/export")
def export(db: Session = Depends(get_db), include_demo: bool = False):
    """Anonymised research export (no names, contacts, tokens, secret answers or free-text answers)."""
    def df(rows, cols):
        return pd.DataFrame([{c: getattr(r, c) for c in cols} for r in rows], columns=cols)
    items_ = [i for i in db.scalars(select(Item)).all() if include_demo or not i.is_demo]
    ids = {i.id for i in items_}
    tables = {
        "items.csv": df(items_, ["id", "kind", "category", "zone_id", "event_date", "status", "created_at",
                                 "expires_at", "is_demo"]).assign(has_image=[bool(i.image_file) for i in items_],
                                                                  title=[i.title if not privacy.is_sensitive(i.category) else "" for i in items_],
                                                                  description=[i.description if not privacy.is_sensitive(i.category) else "" for i in items_]),
        "matches.csv": df([m for m in db.scalars(select(Match)).all() if m.lost_id in ids],
                          ["id", "lost_id", "found_id", "score_total", "score_text", "score_image", "score_category",
                           "score_date", "score_location", "rank_for_lost", "user_feedback"]),
        "claims.csv": df([c for c in db.scalars(select(Claim)).all() if c.found_id in ids],
                         ["id", "found_id", "lost_id", "status", "answer_similarity", "created_at", "decided_at"]),
        "status_events.csv": df([e for e in db.scalars(select(StatusEvent)).all() if e.item_id in ids],
                                ["item_id", "from_status", "to_status", "timestamp"]),
        "feedback.csv": df(db.scalars(select(Feedback)).all(), ["id", "rating", "comment", "created_at"]),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, t in tables.items():
            z.writestr(name, t.to_csv(index=False))
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip",
                             headers={"Content-Disposition": "attachment; filename=foundit_export.zip"})
