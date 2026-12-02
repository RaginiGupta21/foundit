"""Background jobs (run after the HTTP response is sent)."""
from app.db.database import SessionLocal
from app.services import match_service


def match_task(item_id: int):
    with SessionLocal() as db:
        match_service.compute_matches_for_item(db, item_id)
