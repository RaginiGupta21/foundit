"""Pydantic request bodies (responses are plain dicts built by the services)."""
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ItemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    color: Optional[str] = None
    brand: Optional[str] = None
    zone_id: Optional[int] = None
    event_date: Optional[date] = None
    reporter_name: Optional[str] = None
    reporter_contact: Optional[str] = None
    verification_question: Optional[str] = None
    verification_answer: Optional[str] = None


class ClaimCreate(BaseModel):
    found_id: int
    answer: str = Field(min_length=1, max_length=300)
    contact: str = Field(min_length=1, max_length=120)
    name: Optional[str] = Field(default=None, max_length=60)
    lost_id: Optional[int] = None
    lost_token: Optional[str] = None


class ClaimDecision(BaseModel):
    decision: Literal["approve", "reject"]


class MatchFeedback(BaseModel):
    feedback: Literal["good", "bad"]


class FlagIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=500)


class AdminStatus(BaseModel):
    status: Literal["closed", "open"]
