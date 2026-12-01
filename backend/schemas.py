"""Pydantic request/response schemas (Phase 1: auth + meta)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    role: str  # validated in the route: only collector/recycler may self-register
    language: str = "en"
    phone: Optional[str] = None
    company_name: Optional[str] = None


class LoginIn(BaseModel):
    username: str
    password: str


class ScanConfirmIn(BaseModel):
    category_key: str = Field(min_length=1, max_length=32)
    weight_kg: Optional[float] = Field(default=None, gt=0, le=500)
    weight_source: str = "unmeasured"
    acknowledge_hazard: bool = False


class LanguageIn(BaseModel):
    language: str = Field(pattern=r"^(en|hi)$")


class LotPublishIn(BaseModel):
    category_key: str = Field(min_length=1, max_length=32)
    note: Optional[str] = Field(default=None, max_length=280)


class BidIn(BaseModel):
    price_per_unit: float = Field(gt=0, le=100000)
    conditions: Optional[str] = Field(default=None, max_length=280)
    proposed_pickup_at: Optional[datetime] = None


class PickupCollectedIn(BaseModel):
    actual_weight_kg: float = Field(gt=0, le=500)
    note: Optional[str] = Field(default=None, max_length=280)


class PickupVerifyIn(BaseModel):
    category_matches: bool
    purity_percent: float = Field(ge=0, le=100)
    contamination_notes: Optional[str] = Field(default=None, max_length=500)
    adjustment_factor: float = Field(default=1.0, ge=0.5, le=1.0)


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    display_name: str
    language: str
    is_demo: bool
    collector_profile: Optional[dict] = None
    recycler_profile: Optional[dict] = None


class CategoryOut(BaseModel):
    id: int
    key: str
    name: str
    name_hi: str
    crate_number: Optional[int] = None
    color_name: str
    color_hex: str
    icon_key: str
    hazard_level: str
    guidance_en: str
    guidance_hi: str
    threshold_kg: Optional[float] = None
    review_required: bool
