"""Tests for the mock inference provider."""

import io

import pytest
from PIL import Image
from shared.taxonomy import CATEGORY_KEYS
from vision_engine import predict_image
from vision_engine.interface import InvalidImage


@pytest.fixture(scope="module")
def image_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (90, 90, 90)).save(buf, format="PNG")
    return buf.getvalue()


def test_deterministic_per_image(image_bytes):
    a = predict_image(image_bytes, "component")
    b = predict_image(image_bytes, "component")
    assert a.label_key == b.label_key
    assert a.confidence == b.confidence
    assert a.hazard_flags == b.hazard_flags
    assert a.source == "mock"
    assert a.inference_ms >= 0.0


def test_invalid_payload_rejected():
    with pytest.raises(InvalidImage):
        predict_image(b"not-an-image", "component")
    with pytest.raises(InvalidImage):
        predict_image(b"", "component")


def test_whole_device_mode(image_bytes):
    pred = predict_image(image_bytes, "whole_device")
    assert pred.label_key.startswith("device_")
    assert pred.mode == "whole_device"
    assert pred.metadata["handling"] == "hand_over_whole"
    assert len(pred.metadata["likely_categories"]) >= 2


def test_component_mode_uses_taxonomy_labels(image_bytes):
    pred = predict_image(image_bytes, "component")
    assert pred.label_key in CATEGORY_KEYS
    assert pred.decision in {"propose", "needs_review", "hazard_warning"}
    assert pred.metadata["provider"] == "mock"
    assert "not a trained model" in pred.metadata["disclaimer"]


def test_provider_selection_error(image_bytes):
    from vision_engine import get_provider

    with pytest.raises(ValueError):
        get_provider("does-not-exist")
