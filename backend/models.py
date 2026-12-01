"""SQLAlchemy models — SortAI prototype schema (Phase 1).

The schema covers the full prototype domain (scans → inventory → marketplace →
pickups → simulated payments) as specified in the project brief §12. Business
logic lands phase by phase; the tables exist up front so services build on a
stable schema. IDs are integers; statuses are plain strings validated in
services/schemas (SQLite-friendly; PostgreSQL-ready).

Honesty markers baked into the schema:
- ``users.is_demo`` flags seeded fictional accounts.
- ``scans.source`` records which inference source produced a prediction.
- ``payment_records.is_demo`` defaults to True: simulated payments only.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


ROLES = ("collector", "shop_owner", "recycler", "admin")
SELF_REGISTER_ROLES = ("collector", "recycler")

RECYCLER_STATUSES = ("pending", "verified", "rejected", "suspended")
SCAN_STATUSES = ("pending_review", "confirmed", "corrected", "rejected", "review")
WEIGHT_SOURCES = ("unmeasured", "manual", "scale", "demo")
ITEM_STATUSES = ("available", "reserved", "collected", "disputed")
LOT_STATUSES = ("open", "reserved", "sold", "cancelled")
BID_STATUSES = ("active", "withdrawn", "rejected", "accepted", "expired")
PICKUP_STATUSES = (
    "scheduled",
    "collector_ready",
    "collected",
    "quality_verified",
    "payment_recorded",
    "completed",
    "cancelled",
    "disputed",
)
HAZARD_LEVELS = ("none", "caution", "hazard")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(20), nullable=False)  # one of ROLES
    display_name = Column(String(120), nullable=False)
    phone = Column(String(24), nullable=True)
    language = Column(String(8), nullable=False, default="en")
    is_demo = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    last_login_at = Column(DateTime, nullable=True)


class CollectorProfile(Base):
    __tablename__ = "collector_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    centre_name = Column(String(120), nullable=True)
    location_label = Column(String(160), nullable=True)  # coarse area label only, never GPS
    default_language = Column(String(8), nullable=False, default="en")
    created_at = Column(DateTime, nullable=False, default=utcnow)


class RecyclerProfile(Base):
    __tablename__ = "recycler_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    company_name = Column(String(160), nullable=False)
    categories_handled = Column(JSON, nullable=False, default=list)
    verification_status = Column(String(20), nullable=False, default="pending")
    verification_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class MaterialCategory(Base):
    __tablename__ = "material_categories"

    id = Column(Integer, primary_key=True)
    key = Column(String(32), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    name_hi = Column(String(160), nullable=False, default="")
    crate_number = Column(Integer, nullable=True)  # null for Unknown/Review
    color_name = Column(String(20), nullable=False)
    color_hex = Column(String(9), nullable=False)
    icon_key = Column(String(32), nullable=False, default="question")
    hazard_level = Column(String(12), nullable=False, default="none")
    guidance_en = Column(Text, nullable=False, default="")
    guidance_hi = Column(Text, nullable=False, default="")
    threshold_kg = Column(Float, nullable=True)  # pickup threshold; null = manual rule
    review_required = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Crate(Base):
    __tablename__ = "crates"

    id = Column(Integer, primary_key=True)
    collector_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    category_id = Column(Integer, ForeignKey("material_categories.id"), nullable=False)
    label = Column(String(60), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        UniqueConstraint("collector_user_id", "category_id", "label", name="uq_crate_owner_cat_label"),
    )


class Scan(Base):
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True)
    collector_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    image_path = Column(String(255), nullable=True)
    image_hash = Column(String(64), index=True, nullable=True)
    mode = Column(String(20), nullable=False, default="component")  # whole_device | component
    status = Column(String(20), nullable=False, default="pending_review")
    source = Column(String(20), nullable=False)  # mock | heuristic | trained | manual
    predicted_category_key = Column(String(32), nullable=True)
    predicted_label = Column(String(160), nullable=True)
    confidence = Column(Float, nullable=True)
    decision = Column(String(20), nullable=True)  # propose | needs_review | hazard_warning
    hazard_flags = Column(JSON, nullable=False, default=list)
    warnings = Column(JSON, nullable=False, default=list)
    needs_review = Column(Boolean, nullable=False, default=False)
    review_reason = Column(String(120), nullable=True)
    item_description = Column(String(240), nullable=True)
    model_version = Column(String(40), nullable=True)
    inference_ms = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    confirmed_category_id = Column(Integer, ForeignKey("material_categories.id"), nullable=True)
    confirmed_at = Column(DateTime, nullable=True)


class ClassificationResult(Base):
    __tablename__ = "classification_results"

    id = Column(Integer, primary_key=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), index=True, nullable=False)
    provider = Column(String(20), nullable=False)
    label_key = Column(String(32), nullable=False)
    label_name = Column(String(160), nullable=False)
    confidence = Column(Float, nullable=False)
    top_predictions = Column(JSON, nullable=False, default=list)
    hazard_flags = Column(JSON, nullable=False, default=list)
    decision = Column(String(20), nullable=False)
    needs_review = Column(Boolean, nullable=False, default=False)
    review_reason = Column(String(120), nullable=True)
    model_version = Column(String(40), nullable=True)
    inference_ms = Column(Float, nullable=True)
    metadata_json = Column("metadata", JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class HazardAlert(Base):
    __tablename__ = "hazard_alerts"

    id = Column(Integer, primary_key=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), index=True, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    alert_key = Column(String(40), nullable=False)  # i18n message key
    severity = Column(String(12), nullable=False, default="caution")  # info | caution | high
    acknowledged = Column(Boolean, nullable=False, default=False)
    acknowledged_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class CrateItem(Base):
    """One confirmed item inside a crate (the crate inventory row)."""

    __tablename__ = "crate_items"

    id = Column(Integer, primary_key=True)
    crate_id = Column(Integer, ForeignKey("crates.id"), index=True, nullable=False)
    scan_id = Column(Integer, ForeignKey("scans.id"), unique=True, nullable=True)
    collector_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    category_id = Column(Integer, ForeignKey("material_categories.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    weight_kg = Column(Float, nullable=True)
    weight_source = Column(String(12), nullable=False, default="unmeasured")
    predicted_category_key = Column(String(32), nullable=True)
    confidence = Column(Float, nullable=True)
    safety_flags = Column(JSON, nullable=False, default=list)
    correction_history = Column(JSON, nullable=False, default=list)
    status = Column(String(12), nullable=False, default="available")
    lot_id = Column(Integer, ForeignKey("material_lots.id"), index=True, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class InventoryTransaction(Base):
    """Append-only audit trail for inventory changes."""

    __tablename__ = "inventory_transactions"

    id = Column(Integer, primary_key=True)
    crate_item_id = Column(Integer, ForeignKey("crate_items.id"), index=True, nullable=False)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    change_type = Column(String(24), nullable=False)  # add | weight_update | reserve | release | publish | collect | dispute
    quantity_before = Column(Integer, nullable=True)
    quantity_after = Column(Integer, nullable=True)
    weight_before = Column(Float, nullable=True)
    weight_after = Column(Float, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class MaterialLot(Base):
    """A published, category-specific bundle of inventory offered for bidding."""

    __tablename__ = "material_lots"

    id = Column(Integer, primary_key=True)
    code = Column(String(24), unique=True, nullable=False)  # e.g. LOT-2026-0001
    category_id = Column(Integer, ForeignKey("material_categories.id"), nullable=False)
    collector_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    title = Column(String(160), nullable=False)
    description = Column(Text, nullable=True)
    unit = Column(String(8), nullable=False, default="kg")  # kg | units
    estimated_weight_kg = Column(Float, nullable=True)
    estimated_units = Column(Integer, nullable=True)
    min_acceptable_purity = Column(Float, nullable=True)
    status = Column(String(12), nullable=False, default="open")
    published_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class PickupRequest(Base):
    """Collector-initiated request created when a threshold is reached."""

    __tablename__ = "pickup_requests"

    id = Column(Integer, primary_key=True)
    collector_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    category_id = Column(Integer, ForeignKey("material_categories.id"), nullable=False)
    lot_id = Column(Integer, ForeignKey("material_lots.id"), nullable=True)
    status = Column(String(12), nullable=False, default="published")  # open | published | closed
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Bid(Base):
    __tablename__ = "bids"

    id = Column(Integer, primary_key=True)
    lot_id = Column(Integer, ForeignKey("material_lots.id"), index=True, nullable=False)
    recycler_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    price_per_unit = Column(Float, nullable=False)
    unit = Column(String(8), nullable=False, default="kg")
    estimated_total = Column(Float, nullable=False)
    conditions = Column(Text, nullable=True)
    proposed_pickup_at = Column(DateTime, nullable=True)
    proposed_pickup_note = Column(String(160), nullable=True)
    submitted_at = Column(DateTime, nullable=False, default=utcnow)
    edited_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    status = Column(String(12), nullable=False, default="active")


class Pickup(Base):
    __tablename__ = "pickups"

    id = Column(Integer, primary_key=True)
    lot_id = Column(Integer, ForeignKey("material_lots.id"), unique=True, nullable=False)
    bid_id = Column(Integer, ForeignKey("bids.id"), unique=True, nullable=False)
    collector_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    recycler_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    scheduled_at = Column(DateTime, nullable=True)
    status = Column(String(20), nullable=False, default="scheduled")
    actual_weight_kg = Column(Float, nullable=True)
    collected_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class PurityInspection(Base):
    __tablename__ = "purity_inspections"

    id = Column(Integer, primary_key=True)
    pickup_id = Column(Integer, ForeignKey("pickups.id"), unique=True, nullable=False)
    inspected_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    category_matches = Column(Boolean, nullable=True)
    purity_percent = Column(Float, nullable=True)
    contamination_notes = Column(Text, nullable=True)
    adjustment_factor = Column(Float, nullable=False, default=1.0)
    adjusted_amount = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class PaymentRecord(Base):
    """Simulated payment record. ``is_demo`` is always True in the prototype."""

    __tablename__ = "payment_records"

    id = Column(Integer, primary_key=True)
    pickup_id = Column(Integer, ForeignKey("pickups.id"), unique=True, nullable=False)
    agreed_amount = Column(Float, nullable=False)
    final_amount = Column(Float, nullable=False)
    method = Column(String(24), nullable=False, default="demo_transfer")
    reference = Column(String(40), unique=True, nullable=False)
    status = Column(String(12), nullable=False, default="recorded")
    is_demo = Column(Boolean, nullable=False, default=True)
    recorded_at = Column(DateTime, nullable=False, default=utcnow)


class UserCorrection(Base):
    """Collector corrections. ``counted_for_training`` is False until curated —
    a user correction is not automatically verified ground truth."""

    __tablename__ = "user_corrections"

    id = Column(Integer, primary_key=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    predicted_category_key = Column(String(32), nullable=True)
    corrected_category_id = Column(Integer, ForeignKey("material_categories.id"), nullable=False)
    note = Column(Text, nullable=True)
    counted_for_training = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(50), nullable=False)
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(String(50), nullable=False)
    detail = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=utcnow)
