"""Marketplace service: publish lots, take bids, verify pickups, record demo payments.

Prototype rules enforced here (not only in the UI):

- A lot can only be published from a crate whose measured weight has reached the
  category pickup threshold, and only from items that are still ``available``.
- Published items are reserved so they cannot be published twice.
- Only a **verified** recycler may bid, and only for categories it handles.
- A collector can accept exactly one active bid; the rest are rejected and a
  pickup is scheduled.
- The collector records the handover weight, the recycler records a quality
  inspection, and only then can a payment be recorded.
- Every payment is simulated: ``is_demo`` is always true and the label is
  "Demo Payment — No Money Transferred". No bank/UPI details are collected.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.models import (
    Bid,
    CrateItem,
    InventoryTransaction,
    MaterialCategory,
    MaterialLot,
    PaymentRecord,
    Pickup,
    PickupRequest,
    PurityInspection,
    RecyclerProfile,
    User,
)
from backend.services.audit import record as audit

BID_TTL_HOURS = 72
MAX_PRICE_PER_UNIT = 100_000.0
PAYMENT_METHOD = "demo_transfer"
PAYMENT_LABEL = "Demo Payment — No Money Transferred"
PICKUP_ACTIVE = ("scheduled", "collector_ready", "collected", "quality_verified")


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _naive(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is not None:
        return value.replace(tzinfo=None)
    return value


def _money(value: float) -> float:
    return round(float(value) + 1e-9, 2)


def _kg(value: float) -> float:
    return round(float(value) + 1e-9, 3)


def category_out(row: MaterialCategory | None) -> dict | None:
    if row is None:
        return None
    return {
        "key": row.key,
        "name": row.name,
        "name_hi": row.name_hi,
        "crate_number": row.crate_number,
        "color_name": row.color_name,
        "color_hex": row.color_hex,
        "icon_key": row.icon_key,
        "hazard_level": row.hazard_level,
        "guidance_en": row.guidance_en,
        "guidance_hi": row.guidance_hi,
        "threshold_kg": row.threshold_kg,
        "review_required": row.review_required,
    }


def _category(db: Session, category_id: int) -> MaterialCategory | None:
    return db.get(MaterialCategory, category_id)


def _category_by_key(db: Session, key: str) -> MaterialCategory:
    category = (
        db.query(MaterialCategory)
        .filter(MaterialCategory.key == key, MaterialCategory.is_active.is_(True))
        .first()
    )
    if category is None:
        raise HTTPException(status_code=422, detail="Unknown material category")
    return category


def _recycler_profile(db: Session, user: User) -> RecyclerProfile:
    profile = db.query(RecyclerProfile).filter(RecyclerProfile.user_id == user.id).first()
    if profile is None:
        raise HTTPException(status_code=403, detail="No recycler profile for this account")
    return profile


def _handled_keys(profile: RecyclerProfile) -> list[str]:
    return [str(key) for key in (profile.categories_handled or [])]


def publishable(db: Session, user: User) -> list[dict]:
    """Crates with available items, their threshold state and publishability."""
    categories = (
        db.query(MaterialCategory)
        .filter(
            MaterialCategory.is_active.is_(True),
            MaterialCategory.crate_number.is_not(None),
            MaterialCategory.review_required.is_(False),
        )
        .order_by(MaterialCategory.crate_number)
        .all()
    )
    items = (
        db.query(CrateItem)
        .filter(CrateItem.collector_user_id == user.id, CrateItem.status == "available")
        .all()
    )
    by_category: dict[int, list[CrateItem]] = {}
    for item in items:
        by_category.setdefault(item.category_id, []).append(item)

    active_lots = (
        db.query(MaterialLot)
        .filter(
            MaterialLot.collector_user_id == user.id,
            MaterialLot.status.in_(("open", "reserved")),
        )
        .all()
    )
    lot_by_category: dict[int, MaterialLot] = {}
    for lot in active_lots:
        previous = lot_by_category.get(lot.category_id)
        if previous is None or lot.id > previous.id:
            lot_by_category[lot.category_id] = lot

    rows = []
    for category in categories:
        cat_items = by_category.get(category.id, [])
        weight = sum((item.weight_kg or 0.0) for item in cat_items)
        weighed = [item for item in cat_items if item.weight_kg is not None]
        threshold = category.threshold_kg
        existing = lot_by_category.get(category.id)
        ready = bool(
            cat_items
            and threshold
            and weight + 1e-9 >= threshold
            and existing is None
        )
        rows.append(
            {
                "category": category_out(category),
                "item_count": len(cat_items),
                "weight_kg": _kg(weight),
                "unweighed_items": len(cat_items) - len(weighed),
                "threshold_kg": threshold,
                "threshold_reached": bool(threshold and weight + 1e-9 >= threshold),
                "ready": ready,
                "existing_lot_id": existing.id if existing else None,
                "existing_lot_code": existing.code if existing else None,
                "existing_lot_status": existing.status if existing else None,
            }
        )
    return rows


def _next_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    base = db.query(MaterialLot).count()
    for offset in range(1, 100):
        code = f"LOT-{year}-{base + offset:04d}"
        exists = db.query(MaterialLot).filter(MaterialLot.code == code).first()
        if exists is None:
            return code
    raise HTTPException(status_code=500, detail="Could not allocate a lot code")


def _lot_quantity(lot: MaterialLot) -> float:
    if lot.unit == "units":
        return float(lot.estimated_units or 0)
    return float(lot.estimated_weight_kg or 0)


def _pickup_quantity(pickup: Pickup, lot: MaterialLot) -> float:
    if lot.unit == "units":
        return float(lot.estimated_units or 0)
    if pickup.actual_weight_kg is not None:
        return float(pickup.actual_weight_kg)
    return float(lot.estimated_weight_kg or 0)


def _agreed_amount(pickup: Pickup, bid: Bid, lot: MaterialLot) -> float:
    return _money(bid.price_per_unit * _pickup_quantity(pickup, lot))


def publish_lot(
    db: Session,
    user: User,
    category_key: str,
    note: str | None = None,
) -> MaterialLot:
    category = _category_by_key(db, category_key)
    if category.review_required or category.crate_number is None:
        raise HTTPException(status_code=422, detail="This category cannot be published as a lot")
    if not category.threshold_kg:
        raise HTTPException(status_code=422, detail="This category has no pickup threshold")

    existing = (
        db.query(MaterialLot)
        .filter(
            MaterialLot.collector_user_id == user.id,
            MaterialLot.category_id == category.id,
            MaterialLot.status.in_(("open", "reserved")),
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"This crate is already published as {existing.code}",
        )

    items = (
        db.query(CrateItem)
        .filter(
            CrateItem.collector_user_id == user.id,
            CrateItem.category_id == category.id,
            CrateItem.status == "available",
        )
        .order_by(CrateItem.created_at)
        .all()
    )
    if not items:
        raise HTTPException(status_code=422, detail="There are no available items in this crate")

    weight = sum((item.weight_kg or 0.0) for item in items)
    if weight + 1e-9 < category.threshold_kg:
        raise HTTPException(
            status_code=409,
            detail={
                "message": (
                    "This crate has not reached its pickup weight yet. "
                    f"Measured {_kg(weight)} kg of {category.threshold_kg} kg."
                ),
                "weight_kg": _kg(weight),
                "threshold_kg": category.threshold_kg,
            },
        )

    unweighed = sum(1 for item in items if item.weight_kg is None)
    description = (
        f"Published from {len(items)} confirmed item(s). "
        f"Measured weight {_kg(weight)} kg."
    )
    if unweighed:
        description += (
            f" {unweighed} item(s) are unweighed, so the weight is a minimum estimate."
        )
    if note:
        description += f" Collector note: {note}"

    lot = MaterialLot(
        code=_next_code(db),
        category_id=category.id,
        collector_user_id=user.id,
        title=f"{category.name} ({_kg(weight)} kg)",
        description=description,
        unit="kg",
        estimated_weight_kg=_kg(weight),
        estimated_units=len(items),
        status="open",
        published_at=_now(),
    )
    db.add(lot)
    db.flush()

    for item in items:
        item.status = "reserved"
        item.lot_id = lot.id
        db.add(
            InventoryTransaction(
                crate_item_id=item.id,
                actor_user_id=user.id,
                change_type="publish",
                quantity_before=item.quantity,
                quantity_after=item.quantity,
                weight_before=item.weight_kg,
                weight_after=item.weight_kg,
                note=f"Published to {lot.code}",
            )
        )

    db.add(
        PickupRequest(
            collector_user_id=user.id,
            category_id=category.id,
            lot_id=lot.id,
            status="published",
            note=note,
        )
    )
    audit(
        db,
        user.id,
        "lot.published",
        "material_lot",
        lot.id,
        {"code": lot.code, "category": category.key, "weight_kg": _kg(weight)},
    )
    db.commit()
    db.refresh(lot)
    return lot


def lot_out(
    db: Session,
    lot: MaterialLot,
    *,
    include_bids: bool = False,
    viewer: User | None = None,
) -> dict:
    category = _category(db, lot.category_id)
    bids = (
        db.query(Bid)
        .filter(Bid.lot_id == lot.id)
        .order_by(Bid.submitted_at.desc(), Bid.id.desc())
        .all()
    )
    active = [bid for bid in bids if bid.status == "active"]
    best = max((bid.price_per_unit for bid in active), default=None)
    collector = db.get(User, lot.collector_user_id)
    recyclers = {
        bid.recycler_user_id: db.get(User, bid.recycler_user_id)
        for bid in bids
    }
    pickup = db.query(Pickup).filter(Pickup.lot_id == lot.id).first()
    payment = (
        db.query(PaymentRecord).filter(PaymentRecord.pickup_id == pickup.id).first()
        if pickup
        else None
    )
    my_bid = None
    if viewer is not None:
        my_bid = next(
            (bid for bid in bids if bid.recycler_user_id == viewer.id),
            None,
        )

    return {
        "id": lot.id,
        "code": lot.code,
        "title": lot.title,
        "description": lot.description,
        "status": lot.status,
        "unit": lot.unit,
        "estimated_weight_kg": lot.estimated_weight_kg,
        "estimated_units": lot.estimated_units,
        "category": category_out(category),
        "collector": {
            "id": collector.id if collector else None,
            "display_name": collector.display_name if collector else None,
            "is_demo": collector.is_demo if collector else None,
        },
        "published_at": lot.published_at.isoformat() if lot.published_at else None,
        "closed_at": lot.closed_at.isoformat() if lot.closed_at else None,
        "bid_count": len(bids),
        "active_bid_count": len(active),
        "best_price_per_unit": best,
        "bids": [
            bid_out(db, bid, recycler=recyclers.get(bid.recycler_user_id))
            for bid in bids
        ]
        if include_bids
        else [],
        "my_bid": bid_out(db, my_bid, recycler=recyclers.get(my_bid.recycler_user_id))
        if my_bid
        else None,
        "pickup": pickup_out(db, pickup) if pickup else None,
        "payment": payment_out(payment) if payment else None,
    }


def bid_out(db: Session, bid: Bid | None, recycler: User | None = None) -> dict | None:
    if bid is None:
        return None
    if recycler is None:
        recycler = db.get(User, bid.recycler_user_id)
    profile = (
        db.query(RecyclerProfile)
        .filter(RecyclerProfile.user_id == bid.recycler_user_id)
        .first()
    )
    expired = bool(bid.expires_at and _naive(bid.expires_at) < _now())
    return {
        "id": bid.id,
        "lot_id": bid.lot_id,
        "recycler": {
            "id": recycler.id if recycler else None,
            "display_name": recycler.display_name if recycler else None,
            "company_name": profile.company_name if profile else None,
            "is_demo": recycler.is_demo if recycler else None,
            "verification_status": profile.verification_status if profile else None,
        },
        "price_per_unit": bid.price_per_unit,
        "unit": bid.unit,
        "estimated_total": bid.estimated_total,
        "conditions": bid.conditions,
        "proposed_pickup_at": bid.proposed_pickup_at.isoformat()
        if bid.proposed_pickup_at
        else None,
        "submitted_at": bid.submitted_at.isoformat() if bid.submitted_at else None,
        "expires_at": bid.expires_at.isoformat() if bid.expires_at else None,
        "expired": expired,
        "status": "expired" if expired and bid.status == "active" else bid.status,
    }


def pickup_out(db: Session, pickup: Pickup) -> dict:
    lot = db.get(MaterialLot, pickup.lot_id)
    bid = db.get(Bid, pickup.bid_id)
    inspection = (
        db.query(PurityInspection).filter(PurityInspection.pickup_id == pickup.id).first()
    )
    payment = (
        db.query(PaymentRecord).filter(PaymentRecord.pickup_id == pickup.id).first()
    )
    collector = db.get(User, pickup.collector_user_id)
    recycler = db.get(User, pickup.recycler_user_id)
    agreed = _agreed_amount(pickup, bid, lot) if lot and bid else None
    return {
        "id": pickup.id,
        "lot_id": pickup.lot_id,
        "lot_code": lot.code if lot else None,
        "lot_title": lot.title if lot else None,
        "category": category_out(_category(db, lot.category_id)) if lot else None,
        "status": pickup.status,
        "scheduled_at": pickup.scheduled_at.isoformat() if pickup.scheduled_at else None,
        "actual_weight_kg": pickup.actual_weight_kg,
        "collected_at": pickup.collected_at.isoformat() if pickup.collected_at else None,
        "notes": pickup.notes,
        "collector": {
            "id": collector.id if collector else None,
            "display_name": collector.display_name if collector else None,
        },
        "recycler": {
            "id": recycler.id if recycler else None,
            "display_name": recycler.display_name if recycler else None,
        },
        "bid": bid_out(db, bid),
        "agreed_amount": agreed,
        "inspection": {
            "id": inspection.id,
            "category_matches": inspection.category_matches,
            "purity_percent": inspection.purity_percent,
            "contamination_notes": inspection.contamination_notes,
            "adjustment_factor": inspection.adjustment_factor,
            "adjusted_amount": inspection.adjusted_amount,
            "created_at": inspection.created_at.isoformat() if inspection.created_at else None,
        }
        if inspection
        else None,
        "payment": payment_out(payment) if payment else None,
    }


def payment_out(payment: PaymentRecord | None) -> dict | None:
    if payment is None:
        return None
    return {
        "id": payment.id,
        "pickup_id": payment.pickup_id,
        "agreed_amount": payment.agreed_amount,
        "final_amount": payment.final_amount,
        "method": payment.method,
        "reference": payment.reference,
        "status": payment.status,
        "is_demo": True,
        "label": PAYMENT_LABEL,
        "recorded_at": payment.recorded_at.isoformat() if payment.recorded_at else None,
    }


def collector_market(db: Session, user: User) -> dict:
    lots = (
        db.query(MaterialLot)
        .filter(MaterialLot.collector_user_id == user.id)
        .order_by(MaterialLot.created_at.desc(), MaterialLot.id.desc())
        .all()
    )
    pickups = (
        db.query(Pickup)
        .filter(Pickup.collector_user_id == user.id)
        .order_by(Pickup.created_at.desc(), Pickup.id.desc())
        .all()
    )
    payments = (
        db.query(PaymentRecord)
        .join(Pickup, PaymentRecord.pickup_id == Pickup.id)
        .filter(Pickup.collector_user_id == user.id)
        .order_by(PaymentRecord.recorded_at.desc())
        .all()
    )
    return {
        "publishable": publishable(db, user),
        "lots": [lot_out(db, lot, include_bids=True) for lot in lots],
        "pickups": [pickup_out(db, pickup) for pickup in pickups],
        "payments": [payment_out(payment) for payment in payments],
        "demo_payment_label": PAYMENT_LABEL,
    }


def recycler_market(db: Session, user: User) -> dict:
    profile = _recycler_profile(db, user)
    handled = _handled_keys(profile)
    categories = (
        db.query(MaterialCategory).filter(MaterialCategory.key.in_(handled)).all()
        if handled
        else []
    )
    category_ids = [category.id for category in categories]

    lots = []
    if category_ids:
        lots = (
            db.query(MaterialLot)
            .filter(
                MaterialLot.status == "open",
                MaterialLot.category_id.in_(category_ids),
            )
            .order_by(MaterialLot.published_at.desc(), MaterialLot.id.desc())
            .all()
        )
    my_bids = (
        db.query(Bid)
        .filter(Bid.recycler_user_id == user.id)
        .order_by(Bid.submitted_at.desc(), Bid.id.desc())
        .limit(50)
        .all()
    )
    pickups = (
        db.query(Pickup)
        .filter(Pickup.recycler_user_id == user.id)
        .order_by(Pickup.created_at.desc(), Pickup.id.desc())
        .all()
    )
    payments = (
        db.query(PaymentRecord)
        .join(Pickup, PaymentRecord.pickup_id == Pickup.id)
        .filter(Pickup.recycler_user_id == user.id)
        .order_by(PaymentRecord.recorded_at.desc())
        .all()
    )
    verified = profile.verification_status == "verified"
    return {
        "recycler": {
            "id": user.id,
            "display_name": user.display_name,
            "is_demo": user.is_demo,
            "company_name": profile.company_name,
            "verification_status": profile.verification_status,
            "verification_notes": profile.verification_notes,
        },
        "categories_handled": [category_out(category) for category in categories],
        "can_bid": verified,
        "open_lots": [lot_out(db, lot, viewer=user) for lot in lots],
        "my_bids": [
            {
                **bid_out(db, bid),
                "lot": _lot_summary(db, bid.lot_id),
            }
            for bid in my_bids
        ],
        "pickups": [pickup_out(db, pickup) for pickup in pickups],
        "payments": [payment_out(payment) for payment in payments],
        "demo_payment_label": PAYMENT_LABEL,
    }


def _lot_summary(db: Session, lot_id: int) -> dict | None:
    lot = db.get(MaterialLot, lot_id)
    if lot is None:
        return None
    return {
        "id": lot.id,
        "code": lot.code,
        "title": lot.title,
        "status": lot.status,
    }


def place_bid(
    db: Session,
    user: User,
    lot_id: int,
    price_per_unit: float,
    conditions: str | None = None,
    proposed_pickup_at: datetime | None = None,
) -> Bid:
    profile = _recycler_profile(db, user)
    if profile.verification_status != "verified":
        raise HTTPException(
            status_code=403,
            detail="Bidding is locked until recycler verification is complete.",
        )
    if price_per_unit <= 0 or price_per_unit > MAX_PRICE_PER_UNIT:
        raise HTTPException(
            status_code=422,
            detail=f"Price per unit must be between 0 and {MAX_PRICE_PER_UNIT:g}",
        )

    lot = db.get(MaterialLot, lot_id)
    if lot is None:
        raise HTTPException(status_code=404, detail="Lot not found")
    if lot.status != "open":
        raise HTTPException(status_code=409, detail="This lot is not open for bids")
    if lot.collector_user_id == user.id:
        raise HTTPException(status_code=403, detail="You cannot bid on your own lot")

    category = _category(db, lot.category_id)
    if category is None or category.key not in _handled_keys(profile):
        raise HTTPException(
            status_code=403,
            detail="Your recycler profile does not handle this category",
        )

    if proposed_pickup_at is not None:
        proposed_pickup_at = _naive(proposed_pickup_at)
        if proposed_pickup_at < _now() - timedelta(hours=1):
            raise HTTPException(status_code=422, detail="The proposed pickup time is in the past")

    now = _now()
    estimated_total = _money(price_per_unit * _lot_quantity(lot))
    bid = (
        db.query(Bid)
        .filter(
            Bid.lot_id == lot.id,
            Bid.recycler_user_id == user.id,
            Bid.status == "active",
        )
        .first()
    )
    if bid is None:
        bid = Bid(
            lot_id=lot.id,
            recycler_user_id=user.id,
            price_per_unit=price_per_unit,
            unit=lot.unit,
            estimated_total=estimated_total,
            conditions=conditions,
            proposed_pickup_at=proposed_pickup_at,
            expires_at=now + timedelta(hours=BID_TTL_HOURS),
            status="active",
        )
        db.add(bid)
    else:
        bid.price_per_unit = price_per_unit
        bid.estimated_total = estimated_total
        bid.conditions = conditions
        bid.proposed_pickup_at = proposed_pickup_at
        bid.edited_at = now
        bid.expires_at = now + timedelta(hours=BID_TTL_HOURS)

    db.flush()
    audit(
        db,
        user.id,
        "bid.submitted",
        "bid",
        bid.id,
        {"lot": lot.code, "price_per_unit": price_per_unit},
    )
    db.commit()
    db.refresh(bid)
    return bid


def withdraw_bid(db: Session, user: User, lot_id: int) -> Bid:
    bid = (
        db.query(Bid)
        .filter(
            Bid.lot_id == lot_id,
            Bid.recycler_user_id == user.id,
            Bid.status == "active",
        )
        .first()
    )
    if bid is None:
        raise HTTPException(status_code=404, detail="No active bid to withdraw")
    lot = db.get(MaterialLot, lot_id)
    if lot is None or lot.status != "open":
        raise HTTPException(status_code=409, detail="This lot is no longer open")
    bid.status = "withdrawn"
    audit(db, user.id, "bid.withdrawn", "bid", bid.id, {"lot": lot.code})
    db.commit()
    db.refresh(bid)
    return bid


def accept_bid(db: Session, user: User, lot_id: int, bid_id: int) -> Pickup:
    lot = db.get(MaterialLot, lot_id)
    if lot is None:
        raise HTTPException(status_code=404, detail="Lot not found")
    if lot.collector_user_id != user.id:
        raise HTTPException(status_code=403, detail="This lot belongs to another collector")
    if lot.status != "open":
        raise HTTPException(status_code=409, detail="This lot is not open for acceptance")

    bid = db.get(Bid, bid_id)
    if bid is None or bid.lot_id != lot.id:
        raise HTTPException(status_code=404, detail="Bid not found for this lot")
    if bid.status != "active":
        raise HTTPException(status_code=409, detail="This bid is not active")
    if bid.expires_at and _naive(bid.expires_at) < _now():
        bid.status = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="This bid has expired")

    now = _now()
    bid.status = "accepted"
    others = (
        db.query(Bid)
        .filter(Bid.lot_id == lot.id, Bid.id != bid.id, Bid.status == "active")
        .all()
    )
    for other in others:
        other.status = "rejected"
    lot.status = "reserved"
    lot.closed_at = now

    pickup = Pickup(
        lot_id=lot.id,
        bid_id=bid.id,
        collector_user_id=user.id,
        recycler_user_id=bid.recycler_user_id,
        scheduled_at=bid.proposed_pickup_at or (now + timedelta(days=2)),
        status="scheduled",
    )
    db.add(pickup)
    db.flush()
    audit(
        db,
        user.id,
        "bid.accepted",
        "pickup",
        pickup.id,
        {"lot": lot.code, "bid_id": bid.id, "recycler_user_id": bid.recycler_user_id},
    )
    db.commit()
    db.refresh(pickup)
    return pickup


def cancel_lot(db: Session, user: User, lot_id: int) -> MaterialLot:
    lot = db.get(MaterialLot, lot_id)
    if lot is None:
        raise HTTPException(status_code=404, detail="Lot not found")
    if lot.collector_user_id != user.id:
        raise HTTPException(status_code=403, detail="This lot belongs to another collector")
    if lot.status != "open":
        raise HTTPException(status_code=409, detail="Only an open lot can be cancelled")

    lot.status = "cancelled"
    lot.closed_at = _now()
    items = db.query(CrateItem).filter(CrateItem.lot_id == lot.id).all()
    for item in items:
        item.status = "available"
        item.lot_id = None
        db.add(
            InventoryTransaction(
                crate_item_id=item.id,
                actor_user_id=user.id,
                change_type="release",
                quantity_before=item.quantity,
                quantity_after=item.quantity,
                weight_before=item.weight_kg,
                weight_after=item.weight_kg,
                note=f"Released from cancelled {lot.code}",
            )
        )
    for bid in db.query(Bid).filter(Bid.lot_id == lot.id, Bid.status == "active").all():
        bid.status = "rejected"
    request = db.query(PickupRequest).filter(PickupRequest.lot_id == lot.id).first()
    if request:
        request.status = "closed"
    audit(db, user.id, "lot.cancelled", "material_lot", lot.id, {"code": lot.code})
    db.commit()
    db.refresh(lot)
    return lot


def mark_collected(
    db: Session,
    user: User,
    pickup_id: int,
    actual_weight_kg: float,
    note: str | None = None,
) -> Pickup:
    pickup = db.get(Pickup, pickup_id)
    if pickup is None:
        raise HTTPException(status_code=404, detail="Pickup not found")
    if pickup.collector_user_id != user.id:
        raise HTTPException(status_code=403, detail="This pickup belongs to another collector")
    if pickup.status not in ("scheduled", "collector_ready"):
        raise HTTPException(status_code=409, detail="This pickup is not awaiting handover")
    if actual_weight_kg <= 0 or actual_weight_kg > 500:
        raise HTTPException(status_code=422, detail="Weight must be between 0 and 500 kg")

    pickup.actual_weight_kg = _kg(actual_weight_kg)
    pickup.collected_at = _now()
    pickup.status = "collected"
    if note:
        pickup.notes = f"{pickup.notes}\n{note}" if pickup.notes else note

    items = db.query(CrateItem).filter(CrateItem.lot_id == pickup.lot_id).all()
    for item in items:
        item.status = "collected"
        db.add(
            InventoryTransaction(
                crate_item_id=item.id,
                actor_user_id=user.id,
                change_type="collect",
                quantity_before=item.quantity,
                quantity_after=item.quantity,
                weight_before=item.weight_kg,
                weight_after=item.weight_kg,
                note=f"Collected in pickup {pickup.id}",
            )
        )
    audit(
        db,
        user.id,
        "pickup.collected",
        "pickup",
        pickup.id,
        {"actual_weight_kg": _kg(actual_weight_kg)},
    )
    db.commit()
    db.refresh(pickup)
    return pickup


def verify_quality(
    db: Session,
    user: User,
    pickup_id: int,
    category_matches: bool,
    purity_percent: float,
    contamination_notes: str | None = None,
    adjustment_factor: float = 1.0,
) -> PurityInspection:
    pickup = db.get(Pickup, pickup_id)
    if pickup is None:
        raise HTTPException(status_code=404, detail="Pickup not found")
    if pickup.recycler_user_id != user.id:
        raise HTTPException(status_code=403, detail="This pickup belongs to another recycler")
    if pickup.status not in ("collected", "quality_verified"):
        raise HTTPException(
            status_code=409,
            detail="Record the handover weight before inspecting quality",
        )
    if purity_percent < 0 or purity_percent > 100:
        raise HTTPException(status_code=422, detail="Purity must be between 0 and 100 percent")
    if adjustment_factor < 0.5 or adjustment_factor > 1.0:
        raise HTTPException(
            status_code=422,
            detail="Adjustment factor must be between 0.5 and 1.0",
        )

    lot = db.get(MaterialLot, pickup.lot_id)
    bid = db.get(Bid, pickup.bid_id)
    agreed = _agreed_amount(pickup, bid, lot)

    inspection = (
        db.query(PurityInspection).filter(PurityInspection.pickup_id == pickup.id).first()
    )
    if inspection is None:
        inspection = PurityInspection(pickup_id=pickup.id, inspected_by=user.id)
        db.add(inspection)
    inspection.category_matches = category_matches
    inspection.purity_percent = purity_percent
    inspection.contamination_notes = contamination_notes
    inspection.adjustment_factor = adjustment_factor
    inspection.adjusted_amount = _money(agreed * adjustment_factor)

    pickup.status = "quality_verified"
    audit(
        db,
        user.id,
        "pickup.inspected",
        "pickup",
        pickup.id,
        {
            "category_matches": category_matches,
            "purity_percent": purity_percent,
            "adjustment_factor": adjustment_factor,
        },
    )
    db.commit()
    db.refresh(inspection)
    return inspection


def record_demo_payment(db: Session, user: User, pickup_id: int) -> PaymentRecord:
    pickup = db.get(Pickup, pickup_id)
    if pickup is None:
        raise HTTPException(status_code=404, detail="Pickup not found")
    if pickup.recycler_user_id != user.id:
        raise HTTPException(status_code=403, detail="This pickup belongs to another recycler")
    if pickup.status == "completed":
        raise HTTPException(status_code=409, detail="A payment is already recorded for this pickup")
    if pickup.status != "quality_verified":
        raise HTTPException(
            status_code=409,
            detail="Quality inspection must be recorded before a payment",
        )

    existing = (
        db.query(PaymentRecord).filter(PaymentRecord.pickup_id == pickup.id).first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="A payment is already recorded for this pickup")

    lot = db.get(MaterialLot, pickup.lot_id)
    bid = db.get(Bid, pickup.bid_id)
    inspection = (
        db.query(PurityInspection).filter(PurityInspection.pickup_id == pickup.id).first()
    )
    agreed = _agreed_amount(pickup, bid, lot)
    final = inspection.adjusted_amount if inspection and inspection.adjusted_amount is not None else agreed

    payment = PaymentRecord(
        pickup_id=pickup.id,
        agreed_amount=agreed,
        final_amount=_money(final),
        method=PAYMENT_METHOD,
        reference=f"DEMO-{pickup.id:05d}-{secrets.token_hex(3).upper()}",
        status="recorded",
        is_demo=True,
    )
    db.add(payment)
    pickup.status = "completed"
    if lot:
        lot.status = "sold"
    audit(
        db,
        user.id,
        "payment.recorded_demo",
        "payment",
        payment.reference,
        {"pickup_id": pickup.id, "final_amount": payment.final_amount, "is_demo": True},
    )
    db.commit()
    db.refresh(payment)
    return payment
