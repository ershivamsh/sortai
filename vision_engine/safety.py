"""Confidence and hazard decision policy.

Class-specific thresholds: hazardous categories need higher confidence than
ordinary ones, and uncertain results must never be auto-approved. The numbers
below are prototype defaults intended to be tuned with validation data — they
are not scientifically validated values, and a photograph can never certify an
item as safe.
"""

from __future__ import annotations

from typing import Mapping

from shared.taxonomy import UNKNOWN_KEY, category_meta
from vision_engine.interface import Prediction

# Minimum confidence required to propose a category, by hazard level.
THRESHOLDS: Mapping[str, float] = {"none": 0.75, "caution": 0.80, "hazard": 0.85}

# Hazard-related warning message keys (translated in the client i18n files).
W_BATTERY = "battery_hazard_generic"
W_BATTERY_DAMAGED = "battery_damaged"
W_DISPLAY = "display_unknown_construction"


def evaluate(prediction: Prediction) -> Prediction:
    """Apply the safety policy to a raw prediction, in place, and return it."""
    key = prediction.label_key
    meta = category_meta(key)

    if key == UNKNOWN_KEY or meta is None:
        prediction.needs_review = True
        prediction.decision = "needs_review"
        prediction.review_reason = "unknown_or_unsupported"
        prediction.metadata["safety_severity"] = "info"
        return prediction

    level = meta["hazard_level"]
    threshold = THRESHOLDS[level]
    flags = prediction.hazard_flags or []
    confidence = prediction.confidence

    if "damaged_battery" in flags:
        prediction.decision = "hazard_warning"
        prediction.needs_review = True
        prediction.review_reason = "damaged_battery_suspected"
        prediction.warnings = [W_BATTERY_DAMAGED, W_BATTERY]
        prediction.metadata["safety_severity"] = "high"
        return prediction

    if level == "hazard":
        if confidence >= threshold:
            prediction.decision = "hazard_warning"
            prediction.needs_review = False
            prediction.review_reason = None
            prediction.warnings = [W_BATTERY]
            prediction.metadata["safety_severity"] = "high"
        else:
            prediction.needs_review = True
            prediction.decision = "needs_review"
            prediction.review_reason = "hazard_low_confidence"
            prediction.warnings = [W_BATTERY]
            prediction.metadata["safety_severity"] = "high"
        return prediction

    if level == "caution":
        if key == "display":
            prediction.warnings = [W_DISPLAY]
        prediction.metadata["safety_severity"] = "caution"
        if confidence >= threshold:
            prediction.decision = "propose"
            prediction.needs_review = False
        else:
            prediction.decision = "needs_review"
            prediction.needs_review = True
            prediction.review_reason = "low_confidence"
        return prediction

    # Ordinary, non-hazardous category.
    prediction.metadata["safety_severity"] = "info"
    if confidence >= threshold:
        prediction.decision = "propose"
        prediction.needs_review = False
        prediction.review_reason = None
    else:
        prediction.decision = "needs_review"
        prediction.needs_review = True
        prediction.review_reason = "low_confidence"
    return prediction
