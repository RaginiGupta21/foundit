from datetime import date
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.db.database import get_db
from app.db.models import Claim, Flag, Item, StatusEvent, Zone
from app.deps import manage_token, rate_limit
from app.errors import DomainError
from app.schemas import FlagIn, ItemUpdate
from app.services import claim_service, item_service as svc, tasks

router = APIRouter(prefix="/api", tags=["items"])


@router.get("/meta")
def meta(db: Session = Depends(get_db)):
    zones = db.scalars(select(Zone).order_by(Zone.name)).all()
    demo_mode = db.query(Item).filter(Item.is_demo.is_(True)).first() is not None
    return {"demo_mode": demo_mode, "categories": config.CATEGORIES, "sensitive_categories": sorted(config.SENSITIVE_CATEGORIES),
            "zones": [{"id": z.id, "name": z.name, "area_type": z.area_type, "x": z.x, "y": z.y} for z in zones],
            "weights": config.FUSION_WEIGHTS, "expiry_days": config.ITEM_EXPIRY_DAYS,
            "statuses": list(config.ALL_STATUSES), "max_upload_mb": config.MAX_UPLOAD_MB}


@router.post("/items", status_code=201, dependencies=[Depends(rate_limit("create-item", 20, 3600))])
async def create_item(
    background: BackgroundTasks, db: Session = Depends(get_db),
    kind: str = Form(...), title: str = Form(...), category: str = Form(...),
    zone_id: int = Form(...), event_date: date = Form(...), description: str = Form(""),
    color: Optional[str] = Form(None), brand: Optional[str] = Form(None),
    reporter_name: Optional[str] = Form(None), reporter_contact: Optional[str] = Form(None),
    verification_question: Optional[str] = Form(None), verification_answer: Optional[str] = Form(None),
    practice: bool = Form(False),                              # "practice report": never mixes with real reports
    website: Optional[str] = Form(None),                      # honeypot: real users leave it empty
    image: Optional[UploadFile] = File(None),
):
    if website:
        raise DomainError("Submission rejected.", 400)
    raw = await image.read() if image is not None and image.filename else None
    item, token, ignored = svc.create_item(
        db, kind=kind, title=title, description=description, category=category, zone_id=zone_id,
        event_date=event_date, color=color, brand=brand, reporter_name=reporter_name,
        reporter_contact=reporter_contact, verification_question=verification_question,
        verification_answer=verification_answer, image_bytes=raw or None, is_demo=practice)
    background.add_task(tasks.match_task, item.id)
    d = svc.to_dict(item, token)
    d.update({"manage_token": token, "image_ignored": ignored})
    return d


@router.get("/items")
def list_items(db: Session = Depends(get_db), kind: Optional[str] = None, category: Optional[str] = None,
               zone_id: Optional[int] = None, status: str = "active", date_from: Optional[date] = None,
               date_to: Optional[date] = None, q: Optional[str] = None, practice: str = "all",
               limit: int = Query(24, ge=1, le=100), offset: int = Query(0, ge=0)):
    total, rows = svc.list_items(db, kind=kind, category=category, zone_id=zone_id, status=status,
                                 date_from=date_from, date_to=date_to, q=q, practice=practice, limit=limit, offset=offset)
    return {"total": total, "limit": limit, "offset": offset, "items": [svc.to_dict(r) for r in rows]}


@router.get("/items/{item_id}")
def get_item(item_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(manage_token)):
    return svc.to_dict(svc.get_item_or_404(db, item_id), token)


@router.get("/items/{item_id}/image")
def get_image(item_id: int, thumb: int = 0, token: Optional[str] = None, db: Session = Depends(get_db)):
    item = svc.get_item_or_404(db, item_id)
    if not item.image_file or (svc.privacy.is_sensitive(item.category) and not svc.verify_token(item, token)):
        raise DomainError("No image.", 404)
    name = item.image_file.replace(".jpg", "_t.jpg") if thumb else item.image_file
    path = config.UPLOAD_DIR / name
    if not path.exists():
        raise DomainError("No image.", 404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.patch("/items/{item_id}")
def update_item(item_id: int, body: ItemUpdate, background: BackgroundTasks, db: Session = Depends(get_db),
                token: Optional[str] = Depends(manage_token)):
    item = svc.get_item_or_404(db, item_id)
    svc.require_owner(item, token)
    svc.update_item(db, item, body.model_dump(exclude_none=True))
    background.add_task(tasks.match_task, item.id)
    return svc.to_dict(item, token)


@router.post("/items/{item_id}/close")
def close_item(item_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(manage_token)):
    item = svc.get_item_or_404(db, item_id)
    svc.require_owner(item, token)
    if item.status in ("returned", "closed", "expired"):
        raise DomainError("This report is already finished.", 409)
    svc.set_status(db, item, "closed")
    db.commit()
    return svc.to_dict(item, token)


@router.post("/items/{item_id}/returned")
def mark_returned(item_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(manage_token)):
    item = svc.get_item_or_404(db, item_id)
    svc.require_owner(item, token)
    if item.status != "matched":
        raise DomainError("Approve a claim first - only matched items can be marked returned.", 409)
    col = Claim.found_id if item.kind == "found" else Claim.lost_id
    claim = db.scalar(select(Claim).where(col == item.id, Claim.status == "approved"))
    if claim:
        claim_service.mark_returned(db, claim)
    else:
        svc.set_status(db, item, "returned")
        db.commit()
    return svc.to_dict(item, token)


@router.delete("/items/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(manage_token)):
    item = svc.get_item_or_404(db, item_id)
    svc.require_owner(item, token)
    svc.delete_item(db, item)
    return {"deleted": True}


@router.get("/items/{item_id}/timeline")
def timeline(item_id: int, db: Session = Depends(get_db)):
    svc.get_item_or_404(db, item_id)
    ev = db.scalars(select(StatusEvent).where(StatusEvent.item_id == item_id).order_by(StatusEvent.timestamp, StatusEvent.id)).all()
    return [{"from": e.from_status, "to": e.to_status, "at": e.timestamp.isoformat()} for e in ev]


@router.post("/items/{item_id}/flag", dependencies=[Depends(rate_limit("flag", 10, 3600))])
def flag_item(item_id: int, body: FlagIn, db: Session = Depends(get_db)):
    svc.get_item_or_404(db, item_id)
    db.add(Flag(item_id=item_id, reason=body.reason.strip()))
    db.commit()
    return {"flagged": True}
