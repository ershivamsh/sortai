"""Scan endpoints: upload + inference, retrieval, confirm / review / reject."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user, require_roles
from backend.database import get_db
from backend.models import CrateItem, HazardAlert, MaterialCategory, Scan, User
from backend.schemas import ScanConfirmIn
from backend.services import scans as scan_service
from shared.taxonomy import category_meta

router = APIRouter(prefix="/api/scans", tags=["scans"])

SCANNER_ROLES = ("collector", "shop_owner")


def category_public(row: MaterialCategory | None) -> dict | None:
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


def scan_out(db: Session, scan: Scan) -> dict:
    predicted = None
    if scan.predicted_category_key:
        predicted = category_public(
            db.query(MaterialCategory).filter(MaterialCategory.key == scan.predicted_category_key).first()
        )
    meta_predicted = category_meta(scan.predicted_category_key)
    confirmed = None
    if scan.confirmed_category_id:
        confirmed = category_public(db.get(MaterialCategory, scan.confirmed_category_id))
    alerts = (
        db.query(HazardAlert)
        .filter(HazardAlert.scan_id == scan.id)
        .order_by(HazardAlert.id)
        .all()
    )
    item = db.query(CrateItem).filter(CrateItem.scan_id == scan.id).first()
    return {
        "id": scan.id,
        "mode": scan.mode,
        "status": scan.status,
        "source": scan.source,
        "predicted": predicted,
        "predicted_label": scan.predicted_label,
        "predicted_key": scan.predicted_category_key,
        "predicted_crate_number": (meta_predicted or {}).get("crate_number"),
        "confidence": scan.confidence,
        "decision": scan.decision,
        "needs_review": scan.needs_review,
        "review_reason": scan.review_reason,
        "warnings": scan.warnings or [],
        "hazard_flags": scan.hazard_flags or [],
        "item_description": scan.item_description,
        "model_version": scan.model_version,
        "inference_ms": scan.inference_ms,
        "created_at": scan.created_at.isoformat() if scan.created_at else None,
        "confirmed_category": confirmed,
        "item_id": item.id if item else None,
        "crate_id": item.crate_id if item else None,
        "alerts": [
            {"key": a.alert_key, "severity": a.severity, "acknowledged": a.acknowledged}
            for a in alerts
        ],
        "disclaimer": (
            "Mock inference: synthetic prediction for prototype testing, not a trained model "
            "and not a safety certificate."
            if scan.source == "mock"
            else None
        ),
    }


@router.post("", status_code=201)
def upload_scan(
    file: UploadFile = File(...),
    mode: str = Form("component"),
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    image_bytes = file.file.read()
    scan = scan_service.create_scan(db, user, image_bytes, mode, file.content_type)
    return scan_out(db, scan)


@router.get("")
def list_scans(
    limit: int = 20,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 50))
    rows = (
        db.query(Scan)
        .filter(Scan.collector_user_id == user.id)
        .order_by(Scan.created_at.desc(), Scan.id.desc())
        .limit(limit)
        .all()
    )
    return [scan_out(db, scan) for scan in rows]


@router.get("/{scan_id}")
def get_scan(
    scan_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scan = scan_service.get_owned_scan(db, scan_id, user)
    return scan_out(db, scan)


@router.get("/{scan_id}/image")
def get_scan_image(
    scan_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scan = scan_service.get_owned_scan(db, scan_id, user)
    if not scan.image_path:
        raise HTTPException(status_code=404, detail="No image stored for this scan")
    path = Path(scan.image_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image file is missing")
    media = "image/png" if path.suffix == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media)


@router.post("/{scan_id}/confirm", status_code=201)
def confirm_scan(
    scan_id: int,
    payload: ScanConfirmIn,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    scan = scan_service.get_owned_scan(db, scan_id, user)
    result = scan_service.confirm_scan(
        db,
        scan,
        user,
        category_key=payload.category_key,
        weight_kg=payload.weight_kg,
        weight_source=payload.weight_source,
        acknowledge_hazard=payload.acknowledge_hazard,
    )
    return {
        "scan": scan_out(db, scan),
        "item": {
            "id": result["item"].id,
            "crate_id": result["crate"].id,
            "quantity": result["item"].quantity,
            "weight_kg": result["item"].weight_kg,
            "weight_source": result["item"].weight_source,
            "status": result["item"].status,
        },
        "crate": {
            "id": result["crate"].id,
            "label": result["crate"].label,
            "category": category_public(result["category"]),
        },
        "corrected": result["corrected"],
    }


@router.post("/{scan_id}/review")
def review_scan(
    scan_id: int,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    scan = scan_service.get_owned_scan(db, scan_id, user)
    scan = scan_service.send_scan_to_review(db, scan, user)
    return scan_out(db, scan)


@router.post("/{scan_id}/reject")
def reject_scan(
    scan_id: int,
    user: User = Depends(require_roles(*SCANNER_ROLES)),
    db: Session = Depends(get_db),
):
    scan = scan_service.get_owned_scan(db, scan_id, user)
    scan = scan_service.reject_scan(db, scan, user)
    return scan_out(db, scan)
