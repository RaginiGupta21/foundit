from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Feedback
from app.deps import rate_limit
from app.schemas import FeedbackIn
from app.services import analytics_service as an

router = APIRouter(prefix="/api", tags=["analytics"])


@router.get("/analytics/summary")
def summary(include_demo: bool = True, db: Session = Depends(get_db)):
    return an.summary(db, include_demo)


@router.get("/analytics/timeseries")
def timeseries(days: int = 60, include_demo: bool = True, db: Session = Depends(get_db)):
    return an.timeseries(db, max(7, min(days, 365)), include_demo)


@router.get("/analytics/by-category")
def by_category(include_demo: bool = True, db: Session = Depends(get_db)):
    return an.by_category(db, include_demo)


@router.get("/analytics/hotspots")
def hotspots(include_demo: bool = True, db: Session = Depends(get_db)):
    return an.hotspots(db, include_demo)


@router.get("/analytics/match-quality")
def match_quality(include_demo: bool = True, db: Session = Depends(get_db)):
    return an.match_quality(db, include_demo)


@router.post("/feedback", status_code=201, dependencies=[Depends(rate_limit("feedback", 10, 3600))])
def feedback(body: FeedbackIn, db: Session = Depends(get_db)):
    db.add(Feedback(rating=body.rating, comment=(body.comment or "").strip() or None))
    db.commit()
    return {"thanks": True}
