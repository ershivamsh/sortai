"""Tests for the confidence and hazard safety policy."""

from vision_engine.interface import Prediction
from vision_engine.safety import THRESHOLDS, W_BATTERY, W_BATTERY_DAMAGED, W_DISPLAY, evaluate


def mk(key: str, confidence: float, flags: list[str] | None = None) -> Prediction:
    return Prediction(
        label_key=key,
        label_name=key,
        confidence=confidence,
        source="mock",
        mode="component",
        hazard_flags=flags or [],
    )


def test_hazard_thresholds_are_strictly_ordered():
    assert THRESHOLDS["hazard"] > THRESHOLDS["caution"] > THRESHOLDS["none"]


def test_battery_high_confidence_warns_but_can_be_confirmed():
    p = evaluate(mk("battery", 0.90, ["battery_suspected"]))
    assert p.decision == "hazard_warning"
    assert not p.needs_review
    assert W_BATTERY in p.warnings
    assert p.metadata["safety_severity"] == "high"


def test_battery_low_confidence_goes_to_review():
    p = evaluate(mk("battery", 0.60, ["battery_suspected"]))
    assert p.decision == "needs_review"
    assert p.needs_review
    assert p.review_reason == "hazard_low_confidence"


def test_damaged_battery_is_high_priority_warning():
    p = evaluate(mk("battery", 0.95, ["battery_suspected", "damaged_battery"]))
    assert p.decision == "hazard_warning"
    assert p.needs_review  # damaged cells always require human handling review
    assert p.review_reason == "damaged_battery_suspected"
    assert W_BATTERY_DAMAGED in p.warnings


def test_display_confident_still_carries_caution_warning():
    p = evaluate(mk("display", 0.85))
    assert p.decision == "propose"
    assert W_DISPLAY in p.warnings
    assert p.metadata["safety_severity"] == "caution"


def test_display_uncertain_goes_to_review():
    p = evaluate(mk("display", 0.60))
    assert p.decision == "needs_review"


def test_ordinary_category_propose_and_review():
    assert evaluate(mk("cable", 0.90)).decision == "propose"
    low = evaluate(mk("cable", 0.50))
    assert low.decision == "needs_review"
    assert low.review_reason == "low_confidence"


def test_unknown_always_needs_review():
    for conf in (0.30, 0.70, 0.99):
        p = evaluate(mk("unknown", conf))
        assert p.decision == "needs_review"
        assert p.review_reason == "unknown_or_unsupported"


def test_unsupported_label_needs_review():
    p = evaluate(mk("toaster", 0.99))
    assert p.decision == "needs_review"


def test_low_confidence_battery_cannot_be_marked_safe():
    """A low-risk-looking score on a suspected battery must not read as safe."""
    p = evaluate(mk("battery", 0.74, ["battery_suspected"]))
    assert p.decision != "propose"
    assert W_BATTERY in p.warnings
