"""Recycler dashboard aggregates and marketplace actions (bids, pickups, demo payments)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.deps import require_roles
from backend.api.routes_scans import category_public
from backend.database import get_db
from backend.models import Bid, MaterialCategory, MaterialLot, Pickup, RecyclerProfile, User
from backend.schemas import BidIn, PickupVerifyIn
from backend.services import marketplace

router = APIRouter(prefix="/api/recycler", tags=["recycler"])


@router.get("/summary")
def summary(
    user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    profile = db.query(RecyclerProfile).filter(RecyclerProfile.user_id == user.id).first()
    handled_keys = (profile.categories_handled if profile else []) or []
    categories = (
        db.query(MaterialCategory)
        .filter(MaterialCategory.key.in_(handled_keys))
        .all()
        if handled_keys
        else []
    )
    handled = [category_public(c) for c in categories]

    lot_query = db.query(MaterialLot).filter(MaterialLot.status == "open")
    if handled_keys:
        lot_query = lot_query.filter(MaterialLot.category_id.in_([c.id for c in categories]))
    else:
        lot_query = lot_query.filter(MaterialLot.id.is_(None))
    open_lots = lot_query.count()

    active_bids = (
        db.query(Bid)
        .filter(Bid.recycler_user_id == user.id, Bid.status == "active")
        .count()
    )
    active_pickups = (
        db.query(Pickup)
        .filter(
            Pickup.recycler_user_id == user.id,
            Pickup.status.in_(("scheduled", "collector_ready", "collected", "quality_verified")),
        )
        .count()
    )
    completed = (
        db.query(Pickup)
        .filter(Pickup.recycler_user_id == user.id, Pickup.status == "completed")
        .count()
    )

    return {
        "recycler": {
            "id": user.id,
            "display_name": user.display_name,
            "is_demo": user.is_demo,
            "company_name": profile.company_name if profile else None,
            "verification_status": profile.verification_status if profile else "pending",
            "verification_notes": profile.verification_notes if profile else None,
        },
        "categories_handled": handled,
        "stats": {
            "open_lots": open_lots,
            "active_bids": active_bids,
            "active_pickups": active_pickups,
            "completed_pickups": completed,
        },
        "note": (
            "Fictional demo accounts exist for the prototype. In a real deployment, "
            "recycler eligibility must be verified against authoritative records before trading."
        ),
    }


@router.get("/market")
def market(
    user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    return marketplace.recycler_market(db, user)


@router.post("/lots/{lot_id}/bids", status_code=201)
def place_bid(
    lot_id: int,
    payload: BidIn,
    user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    bid = marketplace.place_bid(
        db,
        user,
        lot_id,
        payload.price_per_unit,
        payload.conditions,
        payload.proposed_pickup_at,
    )
    return marketplace.bid_out(db, bid)


@router.delete("/lots/{lot_id}/bids/mine")
def withdraw_bid(
    lot_id: int,
    user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    bid = marketplace.withdraw_bid(db, user, lot_id)
    return marketplace.bid_out(db, bid)


@router.post("/pickups/{pickup_id}/verify")
def verify_pickup(
    pickup_id: int,
    payload: PickupVerifyIn,
    user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    marketplace.verify_quality(
        db,
        user,
        pickup_id,
        payload.category_matches,
        payload.purity_percent,
        payload.contamination_notes,
        payload.adjustment_factor,
    )
    pickup = db.get(Pickup, pickup_id)
    return marketplace.pickup_out(db, pickup)


@router.post("/pickups/{pickup_id}/pay")
def pay_pickup(
    pickup_id: int,
    user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    payment = marketplace.record_demo_payment(db, user, pickup_id)
    return marketplace.payment_out(payment)
