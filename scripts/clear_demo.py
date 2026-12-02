"""Delete all demo data (items flagged is_demo) - run before launching a real pilot."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.db.database import SessionLocal, init_db
from app.db.models import Item
from app.services import item_service

init_db()
with SessionLocal() as db:
    victims = db.query(Item).filter(Item.is_demo.is_(True)).all()
    for v in victims:
        item_service.delete_item(db, v)
    print(f"Deleted {len(victims)} demo items.")
