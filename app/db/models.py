"""SQLAlchemy table definitions (see docs/ARCHITECTURE.md for the ER overview)."""
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (Boolean, Date, DateTime, Float, ForeignKey, Index, Integer,
                        String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    """Naive UTC timestamp (SQLite has no timezone support)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Zone(Base):
    __tablename__ = "zones"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    area_type: Mapped[str] = mapped_column(String(40))
    x: Mapped[float] = mapped_column(Float)   # metres on a local campus plane
    y: Mapped[float] = mapped_column(Float)


class Item(Base):
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(8))                    # lost | found
    title: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(30))
    color: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    brand: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id"))
    event_date: Mapped[date] = mapped_column(Date)
    image_file: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    image_features: Mapped[Optional[str]] = mapped_column(Text, nullable=True)   # JSON cache
    status: Mapped[str] = mapped_column(String(16), default="open")
    reporter_name: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    reporter_contact: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)   # PRIVATE
    manage_token_hash: Mapped[str] = mapped_column(String(64))
    verification_question: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    verification_answer: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # PRIVATE
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    zone: Mapped[Zone] = relationship(lazy="joined")

    __table_args__ = (Index("ix_items_kind_status", "kind", "status"),
                      Index("ix_items_category", "category"))


class Match(Base):
    __tablename__ = "matches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lost_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    found_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    score_total: Mapped[float] = mapped_column(Float)
    score_text: Mapped[float] = mapped_column(Float)
    score_image: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    score_category: Mapped[float] = mapped_column(Float)
    score_date: Mapped[float] = mapped_column(Float)
    score_location: Mapped[float] = mapped_column(Float)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)   # JSON: reasons etc.
    rank_for_lost: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    user_feedback: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)   # good | bad
    __table_args__ = (UniqueConstraint("lost_id", "found_id", name="uq_match_pair"),
                      Index("ix_match_lost", "lost_id"), Index("ix_match_found", "found_id"))


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    found_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    lost_id: Mapped[Optional[int]] = mapped_column(ForeignKey("items.id", ondelete="SET NULL"), nullable=True)
    claimant_name: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    claimant_contact: Mapped[str] = mapped_column(String(120))            # PRIVATE
    claimant_answer: Mapped[str] = mapped_column(String(300))
    answer_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    claim_token_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), default="pending")   # pending|approved|rejected
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class StatusEvent(Base):
    __tablename__ = "status_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    from_status: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str] = mapped_column(String(16))
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rating: Mapped[int] = mapped_column(Integer)          # 1..5
    comment: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Flag(Base):
    """A community report ('this listing looks wrong') for admin moderation."""
    __tablename__ = "flags"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    reason: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
