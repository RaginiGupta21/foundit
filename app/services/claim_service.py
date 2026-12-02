"""Ownership verification and hand-over workflow."""
from sqlalchemy import func, select

from app import config
from app.db.models import Claim, Item, utcnow
from app.errors import DomainError
from app.matching.text_sim import answer_similarity
from app.services import item_service as isvc


def _clean(s, n):
    s = (s or "").strip()
    return s[:n]


def create_claim(db, *, found_id, answer, contact, name=None, lost_id=None, lost_token=None, now=None):
    now = now or utcnow()
    found = isvc.get_item_or_404(db, found_id)
    if found.kind != "found":
        raise DomainError("Only found items can be claimed.")
    if found.status not in config.ACTIVE_STATUSES:
        raise DomainError("This item is no longer available.", 409)
    answer, contact = _clean(answer, 300), _clean(contact, 120)
    if len(answer) < 2:
        raise DomainError("Please answer the verification question.")
    if len(contact) < 3:
        raise DomainError("Please give a way for the finder to reach you.")
    pending = db.scalar(select(func.count()).select_from(Claim)
                        .where(Claim.found_id == found_id, Claim.status == "pending"))
    if pending >= config.MAX_PENDING_CLAIMS_PER_ITEM:
        raise DomainError("Too many pending claims on this item. Please try again later.", 429)
    linked_lost = None
    if lost_id:
        lost = db.get(Item, lost_id)
        if lost and lost.kind == "lost" and isvc.verify_token(lost, lost_token):
            linked_lost = lost.id            # only linked when ownership of the lost report is proven
    token = isvc.new_token()
    claim = Claim(found_id=found_id, lost_id=linked_lost, claimant_name=_clean(name, 60) or None,
                  claimant_contact=contact, claimant_answer=answer,
                  answer_similarity=answer_similarity(answer, found.verification_answer or ""),
                  claim_token_hash=isvc.hash_token(token), status="pending", created_at=now)
    db.add(claim)
    isvc.set_status(db, found, "claim_pending", now)
    if linked_lost:
        isvc.set_status(db, db.get(Item, linked_lost), "claim_pending", now)
    db.commit()
    return claim, token


def verify_claim_token(claim: Claim, token):
    if not token or not isvc.hash_token(token) == claim.claim_token_hash:
        raise DomainError("Invalid claim token.", 403)


def decide(db, claim: Claim, decision: str, now=None):
    now = now or utcnow()
    if claim.status != "pending":
        raise DomainError("This claim was already decided.", 409)
    found = db.get(Item, claim.found_id)
    lost = db.get(Item, claim.lost_id) if claim.lost_id else None
    if decision == "approve":
        claim.status, claim.decided_at = "approved", now
        for other in db.scalars(select(Claim).where(Claim.found_id == found.id, Claim.id != claim.id,
                                                    Claim.status == "pending")).all():
            other.status, other.decided_at = "rejected", now
        isvc.set_status(db, found, "matched", now)
        if lost:
            isvc.set_status(db, lost, "matched", now)
    elif decision == "reject":
        claim.status, claim.decided_at = "rejected", now
        still_pending = db.scalar(select(func.count()).select_from(Claim).where(
            Claim.found_id == found.id, Claim.status == "pending", Claim.id != claim.id))
        if not still_pending and found.status == "claim_pending":
            isvc.set_status(db, found, "open", now)
        if lost and lost.status == "claim_pending":
            isvc.set_status(db, lost, "open", now)
    else:
        raise DomainError("decision must be 'approve' or 'reject'.")
    db.commit()


def mark_returned(db, claim: Claim, now=None):
    now = now or utcnow()
    if claim.status != "approved":
        raise DomainError("Only approved claims can be marked as returned.", 409)
    isvc.set_status(db, db.get(Item, claim.found_id), "returned", now)
    if claim.lost_id and db.get(Item, claim.lost_id):
        isvc.set_status(db, db.get(Item, claim.lost_id), "returned", now)
    db.commit()


def claim_dict(claim: Claim, *, for_finder=False, reveal_contact_of=None) -> dict:
    d = {"id": claim.id, "found_id": claim.found_id, "status": claim.status,
         "created_at": claim.created_at.isoformat(),
         "decided_at": claim.decided_at.isoformat() if claim.decided_at else None}
    if for_finder:
        d.update({"claimant_name": claim.claimant_name, "claimant_contact": claim.claimant_contact,
                  "claimant_answer": claim.claimant_answer,
                  "answer_similarity": round(claim.answer_similarity, 3)})
    if reveal_contact_of is not None:
        d["finder_contact"] = reveal_contact_of.reporter_contact
        d["finder_name"] = reveal_contact_of.reporter_name
    return d
