"""Scan pipeline: store upload, run inference, apply safety policy, persist,
confirm into crate inventory.

Honesty rules enforced here:
- failed inference never becomes a fake success: it produces a manual-review
  scan labelled source="manual" (and the API says so);
- duplicate uploads of the same photo by the same collector are rejected;
- a photo never invents a weight: weight requires an explicit source;
- confirmed scans create exactly one crate item (UNIQUE scan_id);
- corrections are stored as unverified suggestions, not ground truth.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import (
    ClassificationResult,
    Crate,
    CrateItem,
    HazardAlert,
    InventoryTransaction,
    MaterialCategory,
    Scan,
    User,
    UserCorrection,
)
from backend.services.audit import record as audit
from shared.taxonomy import UNKNOWN_KEY
from vision_engine import predict_image
from vision_engine.interface import InvalidImage

ALLOWED_MODES = ("component", "whole_device")
ALLOWED_WEIGHT_SOURCES = ("manual", "scale", "demo")
EXT_BY_TYPE = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
}
DEDUPE_WINDOW_HOURS = 24


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _save_upload(image_bytes: bytes, content_type: str | None) -> tuple[str, str]:
    digest = hashlib.sha256(image_bytes).hexdigest()
    ext = EXT_BY_TYPE.get((content_type or "").split(";")[0].lower(), ".jpg")
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    path = upload_dir / f"{digest}{ext}"
    if not path.exists():
        path.write_bytes(image_bytes)
    return str(path), digest


def create_scan(
    db: Session,
    user: User,
    image_bytes: bytes,
    mode: str,
    content_type: str | None = None,
) -> Scan:
    if mode not in ALLOWED_MODES:
        raise HTTPException(status_code=422, detail="Scan mode must be component or whole_device")
    if not image_bytes:
        raise HTTPException(status_code=422, detail="No image was received")
    if len(image_bytes) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"Image is larger than {settings.max_upload_mb} MB",
        )

    image_hash = hashlib.sha256(image_bytes).hexdigest()
    cutoff = utcnow() - timedelta(hours=DEDUPE_WINDOW_HOURS)
    duplicate = (
        db.query(Scan)
        .filter(
            Scan.collector_user_id == user.id,
            Scan.image_hash == image_hash,
            Scan.created_at >= cutoff,
            Scan.status != "rejected",
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "This photo was already scanned. Open the earlier result instead of scanning again.",
                "scan_id": duplicate.id,
            },
        )

    path, digest = _save_upload(image_bytes, content_type)

    try:
        prediction = predict_image(image_bytes, mode, provider=settings.prediction_provider)
        source = prediction.source
    except InvalidImage:
        raise HTTPException(status_code=422, detail="That file could not be read as an image.")
    except Exception:
        # Inference unavailable: allow manual review without pretending AI ran.
        scan = Scan(
            collector_user_id=user.id,
            image_path=path,
            image_hash=digest,
            mode=mode,
            status="review",
            source="manual",
            needs_review=True,
            review_reason="inference_unavailable",
            decision="needs_review",
        )
        db.add(scan)
        db.flush()
        audit(db, user.id, "scan.manual_review", "scan", scan.id, {"reason": "inference_unavailable"})
        db.commit()
        db.refresh(scan)
        return scan

    scan = Scan(
        collector_user_id=user.id,
        image_path=path,
        image_hash=digest,
        mode=mode,
        status="pending_review",
        source=source,
        predicted_category_key=prediction.label_key,
        predicted_label=prediction.label_name,
        confidence=prediction.confidence,
        decision=prediction.decision,
        hazard_flags=prediction.hazard_flags,
        warnings=prediction.warnings,
        needs_review=prediction.needs_review,
        review_reason=prediction.review_reason,
        item_description=prediction.item_description,
        model_version=prediction.model_version,
        inference_ms=prediction.inference_ms,
    )
    db.add(scan)
    db.flush()

    db.add(
        ClassificationResult(
            scan_id=scan.id,
            provider=prediction.source,
            label_key=prediction.label_key,
            label_name=prediction.label_name,
            confidence=prediction.confidence,
            top_predictions=[
                {"key": key, "confidence": conf} for key, conf in prediction.top_predictions
            ],
            hazard_flags=prediction.hazard_flags,
            decision=prediction.decision,
            needs_review=prediction.needs_review,
            review_reason=prediction.review_reason,
            model_version=prediction.model_version,
            inference_ms=prediction.inference_ms,
            metadata_json={
                "provider": prediction.metadata.get("provider"),
                "disclaimer": prediction.metadata.get("disclaimer"),
                "likely_categories": prediction.metadata.get("likely_categories", []),
                "device": prediction.metadata.get("device"),
            },
        )
    )

    severity = prediction.metadata.get("safety_severity", "info")
    for warning_key in prediction.warnings:
        db.add(
            HazardAlert(
                scan_id=scan.id,
                user_id=user.id,
                alert_key=warning_key,
                severity=severity,
            )
        )

    audit(db, user.id, "scan.created", "scan", scan.id, {"source": source, "decision": prediction.decision})
    db.commit()
    db.refresh(scan)
    return scan


def get_owned_scan(db: Session, scan_id: int, user: User) -> Scan:
    scan = db.get(Scan, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail="Scan not found")
    if scan.collector_user_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="This scan belongs to another collector")
    return scan


def _category_by_key(db: Session, key: str) -> MaterialCategory:
    category = (
        db.query(MaterialCategory)
        .filter(MaterialCategory.key == key, MaterialCategory.is_active.is_(True))
        .first()
    )
    if category is None:
        raise HTTPException(status_code=422, detail="Unknown material category")
    return category


def confirm_scan(
    db: Session,
    scan: Scan,
    user: User,
    category_key: str,
    weight_kg: float | None = None,
    weight_source: str = "unmeasured",
    acknowledge_hazard: bool = False,
) -> dict:
    if scan.collector_user_id != user.id:
        raise HTTPException(status_code=403, detail="This scan belongs to another collector")
    if scan.status not in ("pending_review", "review"):
        raise HTTPException(status_code=409, detail="This scan has already been handled")

    existing = db.query(CrateItem).filter(CrateItem.scan_id == scan.id).first()
    if existing:
        raise HTTPException(status_code=409, detail="This scan is already in a crate")

    if scan.mode == "whole_device":
        raise HTTPException(
            status_code=422,
            detail=(
                "Whole devices are not placed into a single crate. Send the item for review "
                "so a collection centre can separate it safely."
            ),
        )

    category = _category_by_key(db, category_key)
    if category.key == UNKNOWN_KEY or category.review_required:
        raise HTTPException(status_code=422, detail="Unknown items go to review, not to a crate")

    if category.hazard_level == "hazard" and not acknowledge_hazard:
        raise HTTPException(
            status_code=422,
            detail="This is a hazardous category. Acknowledge the safety warning before confirming.",
        )

    if weight_kg is not None:
        if weight_kg <= 0 or weight_kg > 500:
            raise HTTPException(status_code=422, detail="Weight must be between 0 and 500 kg")
        if weight_source not in ALLOWED_WEIGHT_SOURCES:
            raise HTTPException(
                status_code=422,
                detail="A measured weight needs its source: manual, scale or demo",
            )
    else:
        weight_source = "unmeasured"

    crate = (
        db.query(Crate)
        .filter(
            Crate.collector_user_id == user.id,
            Crate.category_id == category.id,
            Crate.is_active.is_(True),
        )
        .first()
    )
    if crate is None:
        crate = Crate(
            collector_user_id=user.id,
            category_id=category.id,
            label=f"Crate {category.crate_number or 'review'}: {category.name}",
        )
        db.add(crate)
        db.flush()

    item = CrateItem(
        crate_id=crate.id,
        scan_id=scan.id,
        collector_user_id=user.id,
        category_id=category.id,
        quantity=1,
        weight_kg=weight_kg,
        weight_source=weight_source,
        predicted_category_key=scan.predicted_category_key,
        confidence=scan.confidence,
        safety_flags=scan.warnings or [],
        status="available",
    )
    db.add(item)
    db.flush()

    db.add(
        InventoryTransaction(
            crate_item_id=item.id,
            actor_user_id=user.id,
            change_type="add",
            quantity_before=0,
            quantity_after=1,
            weight_before=0.0,
            weight_after=weight_kg,
            note="Confirmed scan",
        )
    )

    corrected = scan.predicted_category_key not in (None, category.key)
    if corrected:
        db.add(
            UserCorrection(
                scan_id=scan.id,
                user_id=user.id,
                predicted_category_key=scan.predicted_category_key,
                corrected_category_id=category.id,
                counted_for_training=False,
            )
        )
        scan.status = "corrected"
    else:
        scan.status = "confirmed"

    scan.confirmed_category_id = category.id
    scan.confirmed_at = utcnow()

    if category.hazard_level == "hazard":
        for alert in db.query(HazardAlert).filter(HazardAlert.scan_id == scan.id).all():
            alert.acknowledged = True
            alert.acknowledged_at = utcnow()

    audit(db, user.id, "scan.confirmed", "scan", scan.id, {"category": category.key, "crate_id": crate.id})
    db.commit()
    db.refresh(item)
    db.refresh(scan)
    return {"item": item, "crate": crate, "category": category, "corrected": corrected}


def send_scan_to_review(db: Session, scan: Scan, user: User, reason: str = "collector_request") -> Scan:
    if scan.collector_user_id != user.id:
        raise HTTPException(status_code=403, detail="This scan belongs to another collector")
    if scan.status not in ("pending_review", "review"):
        raise HTTPException(status_code=409, detail="This scan has already been handled")
    scan.status = "review"
    scan.review_reason = reason
    audit(db, user.id, "scan.review", "scan", scan.id, {"reason": reason})
    db.commit()
    db.refresh(scan)
    return scan


def reject_scan(db: Session, scan: Scan, user: User) -> Scan:
    if scan.collector_user_id != user.id:
        raise HTTPException(status_code=403, detail="This scan belongs to another collector")
    if scan.status not in ("pending_review", "review"):
        raise HTTPException(status_code=409, detail="This scan has already been handled")
    scan.status = "rejected"
    audit(db, user.id, "scan.rejected", "scan", scan.id)
    db.commit()
    db.refresh(scan)
    return scan
