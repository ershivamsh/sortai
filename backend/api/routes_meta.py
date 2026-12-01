"""Health check and public meta endpoints (taxonomy catalogue)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models import MaterialCategory
from backend.schemas import CategoryOut

router = APIRouter(tags=["meta"])


@router.get("/api/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:  # noqa: BLE001 — health must report, not raise
        db_status = "error"
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "database": db_status,
        "app": "SortAI",
        "version": "0.1.0",
        "prediction_provider": settings.prediction_provider,
        "inference_note": "Prototype inference is mock/manual only; no trained model claims.",
    }


@router.get("/api/meta/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    # Self-heal the catalogue if seeding was disabled at startup.
    if db.query(MaterialCategory).count() == 0:
        from backend.seed import seed_categories

        seed_categories(db)
    rows = (
        db.query(MaterialCategory)
        .filter(MaterialCategory.is_active.is_(True))
        .order_by(MaterialCategory.crate_number.is_(None), MaterialCategory.crate_number)
        .all()
    )
    return [
        CategoryOut(
            id=row.id,
            key=row.key,
            name=row.name,
            name_hi=row.name_hi,
            crate_number=row.crate_number,
            color_name=row.color_name,
            color_hex=row.color_hex,
            icon_key=row.icon_key,
            hazard_level=row.hazard_level,
            guidance_en=row.guidance_en,
            guidance_hi=row.guidance_hi,
            threshold_kg=row.threshold_kg,
            review_required=row.review_required,
        )
        for row in rows
    ]
