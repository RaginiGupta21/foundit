from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Claim, Item
from app.deps import claim_token, manage_token, rate_limit
from app.errors import DomainError
from app.schemas import ClaimCreate, ClaimDecision
from app.services import claim_service as cs, item_service as svc

router = APIRouter(prefix="/api", tags=["claims"])


@router.post("/claims", status_code=201, dependencies=[Depends(rate_limit("claim", 15, 3600))])
def create_claim(body: ClaimCreate, db: Session = Depends(get_db)):
    claim, token = cs.create_claim(db, found_id=body.found_id, answer=body.answer, contact=body.contact,
                                   name=body.name, lost_id=body.lost_id, lost_token=body.lost_token)
    d = cs.claim_dict(claim)
    d["claim_token"] = token
    return d


def _get_claim(db, claim_id) -> Claim:
    c = db.get(Claim, claim_id)
    if not c:
        raise DomainError("Claim not found.", 404)
    return c


@router.get("/claims/{claim_id}")
def claim_status(claim_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(claim_token)):
    """Claimant view. Finder contact is revealed ONLY after the finder approved the claim."""
    c = _get_claim(db, claim_id)
    cs.verify_claim_token(c, token)
    found = db.get(Item, c.found_id)
    d = cs.claim_dict(c, reveal_contact_of=found if c.status == "approved" else None)
    d["item"] = svc.to_dict(found)
    d["item_status"] = found.status
    return d


@router.get("/items/{item_id}/claims")
def item_claims(item_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(manage_token)):
    item = svc.get_item_or_404(db, item_id)
    svc.require_owner(item, token)
    rows = db.scalars(select(Claim).where(Claim.found_id == item_id).order_by(Claim.created_at.desc())).all()
    return [cs.claim_dict(c, for_finder=True) for c in rows]


@router.post("/claims/{claim_id}/decide")
def decide(claim_id: int, body: ClaimDecision, db: Session = Depends(get_db),
           token: Optional[str] = Depends(manage_token)):
    c = _get_claim(db, claim_id)
    found = db.get(Item, c.found_id)
    svc.require_owner(found, token)               # only the finder decides
    cs.decide(db, c, body.decision)
    return cs.claim_dict(c, for_finder=True)


@router.post("/claims/{claim_id}/received")
def received(claim_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(claim_token)):
    """Claimant confirms they got the item back."""
    c = _get_claim(db, claim_id)
    cs.verify_claim_token(c, token)
    cs.mark_returned(db, c)
    return cs.claim_dict(c)
