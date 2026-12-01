"""Collector-side dashboard aggregates and crate inventory reads.

Aggregates are computed per request from the inventory tables (prototype
scale); this keeps counts and weights consistent with the append-only
inventory transactions instead of a denormalised counter.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from backend.api.deps import require_roles
from backend.database import get_db
from backend.models import (
    CrateItem,
    HazardAlert,
    MaterialCategory,
    PaymentRecord,
    Pickup,
    Scan,
    User,
)
from backend.api.routes_scans import category_public, scan_out
from backend.schemas import LotPublishIn, PickupCollectedIn
from backend.services import marketplace

router = APIRouter(prefix="/api/collector", tags=["collector"])

SCANNER_ROLES = ("collector", "shop_owner")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _naive(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; normalise before comparing."""
    if value is not None and value.tzinfo is not None:
        return value.replace(tzinfo=None)
    return value


def _crate_rows(db: Session, user: User) -> list[dict]:
    categories = (
        db.query(MaterialCategory)
        .filter(MaterialCategory.is_active.is_(True))
        .order_by(MaterialCategory.crate_number.is_(None), MaterialCategory.crate_number)
        .all()
    )
    items = (
        db.query(CrateItem)
        .filter(CrateItem.collector_user_id == user.id)
        .order_by(CrateItem.created_at.desc())
        .all()
    )
    by_category: dict[int, list[CrateItem]] = {}
    for item in items:
        by_category.setdefault(item.category_id, []).append(item)

    rows = []
    for category in categories:
        cat_items = by_category.get(category.id, [])
        available = [i for i in cat_items if i.status == "available"]
        weight = sum((i.weight_kg or 0.0) for i in available)
        weighed = [i for i in available if i.weight_kg is not None]
        threshold = category.threshold_kg
        rows.append(
            {
                "category": category_public(category),
                "item_count": len(available),
                "total_items": len(cat_items),
                "weight_kg": round(weight, 3),
                "weighed_items": len(weighed),
                "threshold_kg": threshold,
                "threshold_reached": bool(threshold and weight >= threshold),
                "progress": min(1.0, round(weight / threshold, 4)) if threshold else None,
                "items": [
                    {
                        "id": i.id,
                        "weight_kg": i.weight_kg,
                        "weight_source": i.weight_source,
                        "status": i.status,
                        "confidence": i.confidence,
                        "created_at": i.created_at.isoformat() if i.created_at else None,
                    }
                    for i in available[:50]
                ],
            }
        )
    return rows


@router.get("/summary")
def summary(
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    start_of_day = _naive(_utcnow()).replace(hour=0, minute=0, second=0, microsecond=0)

    scans = (
        db.query(Scan)
        .filter(Scan.collector_user_id == user.id)
        .order_by(Scan.created_at.desc(), Scan.id.desc())
        .all()
    )
    today_count = sum(1 for s in scans if s.created_at and _naive(s.created_at) >= start_of_day)
    needs_review = sum(1 for s in scans if s.status == "review")
    pending = sum(1 for s in scans if s.status == "pending_review")

    open_alerts = (
        db.query(HazardAlert)
        .filter(HazardAlert.user_id == user.id, HazardAlert.acknowledged.is_(False))
        .count()
    )

    crates = _crate_rows(db, user)
    available_items = sum(c["item_count"] for c in crates)
    crate_weight = round(sum(c["weight_kg"] for c in crates), 3)
    thresholds_reached = sum(1 for c in crates if c["threshold_reached"])

    completed_pickups = (
        db.query(Pickup)
        .filter(Pickup.collector_user_id == user.id, Pickup.status == "completed")
        .count()
    )
    payment_rows = (
        db.query(PaymentRecord)
        .join(Pickup, PaymentRecord.pickup_id == Pickup.id)
        .filter(Pickup.collector_user_id == user.id)
        .all()
    )
    earnings = round(sum(p.final_amount for p in payment_rows), 2)

    return {
        "collector": {
            "id": user.id,
            "display_name": user.display_name,
            "is_demo": user.is_demo,
        },
        "stats": {
            "scans_today": today_count,
            "items_in_crates": available_items,
            "crate_weight_kg": crate_weight,
            "needs_review": needs_review,
            "pending_confirmation": pending,
            "open_hazard_alerts": open_alerts,
            "thresholds_reached": thresholds_reached,
            "completed_pickups": completed_pickups,
            "earnings": earnings,
        },
        "crates": crates,
        "recent_scans": [scan_out(db, s) for s in scans[:10]],
    }


@router.get("/crates")
def crates(
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    return _crate_rows(db, user)


@router.get("/review")
def review_items(
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    scans = (
        db.query(Scan)
        .filter(
            Scan.collector_user_id == user.id,
            or_(
                Scan.status == "review",
                and_(Scan.status == "pending_review", Scan.needs_review.is_(True)),
            ),
        )
        .order_by(Scan.created_at.desc(), Scan.id.desc())
        .limit(50)
        .all()
    )
    return [scan_out(db, scan) for scan in scans]


@router.get("/market")
def market(
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    return marketplace.collector_market(db, user)


@router.post("/lots", status_code=201)
def publish_lot(
    payload: LotPublishIn,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    lot = marketplace.publish_lot(db, user, payload.category_key, payload.note)
    return marketplace.lot_out(db, lot, include_bids=True)


@router.post("/lots/{lot_id}/cancel")
def cancel_lot(
    lot_id: int,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    lot = marketplace.cancel_lot(db, user, lot_id)
    return marketplace.lot_out(db, lot, include_bids=True)


@router.post("/lots/{lot_id}/bids/{bid_id}/accept")
def accept_bid(
    lot_id: int,
    bid_id: int,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    pickup = marketplace.accept_bid(db, user, lot_id, bid_id)
    return marketplace.pickup_out(db, pickup)


@router.post("/pickups/{pickup_id}/collected")
def mark_collected(
    pickup_id: int,
    payload: PickupCollectedIn,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    pickup = marketplace.mark_collected(
        db, user, pickup_id, payload.actual_weight_kg, payload.note
    )
    return marketplace.pickup_out(db, pickup)
