"""Administrator routes: account overview, platform summary, review queue."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.deps import require_roles
from backend.api.routes_scans import scan_out
from backend.database import get_db
from backend.models import (
    AuditEvent,
    Bid,
    HazardAlert,
    MaterialLot,
    PaymentRecord,
    RecyclerProfile,
    Scan,
    User,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users")
def list_users(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "role": u.role,
            "display_name": u.display_name,
            "is_demo": u.is_demo,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]


@router.get("/summary")
def summary(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    users = db.query(User).all()
    by_role: dict[str, int] = {}
    for u in users:
        by_role[u.role] = by_role.get(u.role, 0) + 1

    pending_verifications = (
        db.query(RecyclerProfile)
        .filter(RecyclerProfile.verification_status == "pending")
        .count()
    )
    review_queue = (
        db.query(Scan)
        .filter((Scan.status == "review") | ((Scan.status == "pending_review") & Scan.needs_review.is_(True)))
        .count()
    )
    open_alerts = (
        db.query(HazardAlert).filter(HazardAlert.acknowledged.is_(False)).count()
    )
    open_lots = db.query(MaterialLot).filter(MaterialLot.status == "open").count()
    active_bids = db.query(Bid).filter(Bid.status == "active").count()
    payments = db.query(PaymentRecord).all()
    recent_events = (
        db.query(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(10).all()
    )

    return {
        "users": by_role,
        "users_total": len(users),
        "pending_recycler_verifications": pending_verifications,
        "review_queue": review_queue,
        "open_hazard_alerts": open_alerts,
        "open_lots": open_lots,
        "active_bids": active_bids,
        "demo_payments_total": round(sum(p.final_amount for p in payments), 2),
        "demo_payments_count": len(payments),
        "recent_events": [
            {
                "id": e.id,
                "action": e.action,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "detail": e.detail,
                "created_at": e.created_at.isoformat(),
            }
            for e in recent_events
        ],
        "note": "All payments in this prototype are simulated. No money is transferred.",
    }


@router.get("/review-queue")
def review_queue(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    scans = (
        db.query(Scan)
        .filter((Scan.status == "review") | ((Scan.status == "pending_review") & Scan.needs_review.is_(True)))
        .order_by(Scan.created_at.desc(), Scan.id.desc())
        .limit(50)
        .all()
    )
    out = []
    for scan in scans:
        collector = db.get(User, scan.collector_user_id)
        payload = scan_out(db, scan)
        payload["collector"] = {
            "id": collector.id,
            "display_name": collector.display_name,
            "is_demo": collector.is_demo,
        }
        out.append(payload)
    return out
