from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Item, Match
from app.deps import manage_token
from app.errors import DomainError
from app.schemas import MatchFeedback
from app.services import item_service as svc, match_service

router = APIRouter(prefix="/api", tags=["matches"])


@router.get("/items/{item_id}/matches")
def item_matches(item_id: int, limit: int = 10, db: Session = Depends(get_db)):
    item = svc.get_item_or_404(db, item_id)
    return {"item_id": item.id, "kind": item.kind,
            "matches": match_service.get_matches(db, item, limit=min(limit, 20))}


@router.post("/matches/{match_id}/feedback")
def match_feedback(match_id: int, body: MatchFeedback, db: Session = Depends(get_db),
                   token: Optional[str] = Depends(manage_token)):
    m = db.get(Match, match_id)
    if not m:
        raise DomainError("Match not found.", 404)
    lost, found = db.get(Item, m.lost_id), db.get(Item, m.found_id)
    if not (svc.verify_token(lost, token) or svc.verify_token(found, token)):
        raise DomainError("Only the reporter of one of these items can rate the match.", 403)
    m.user_feedback = body.feedback
    db.commit()
    return {"match_id": m.id, "feedback": m.user_feedback}
