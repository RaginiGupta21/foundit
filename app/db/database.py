"""SQLite engine, session factory and first-run seeding."""
import csv

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app import config


class Base(DeclarativeBase):
    pass


_is_sqlite = config.DATABASE_URL.startswith("sqlite")
engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _pragmas(dbapi_con, _record):
        cur = dbapi_con.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_zones(db) -> int:
    from app.db.models import Zone
    if db.query(Zone).count() > 0 or not config.ZONES_CSV.exists():
        return 0
    n = 0
    with open(config.ZONES_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            db.add(Zone(id=int(row["id"]), name=row["name"], area_type=row["area_type"],
                        x=float(row["x"]), y=float(row["y"])))
            n += 1
    db.commit()
    return n


def init_db():
    from app.db import models  # noqa: F401  (register tables)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_zones(db)
