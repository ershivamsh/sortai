"""Mock inference provider — deterministic, synthetic predictions.

Purpose: let the UI and end-to-end workflow be developed and demonstrated
before a trained model exists. Rules:

- Every result is labelled ``source="mock"`` so it can never be confused with
  real model output.
- Results are deterministic per (image bytes, mode) so repeated uploads of the
  same photo behave consistently and duplicate-detection can be tested.
- Scenario coverage deliberately includes hazard, low-confidence and unknown
  cases so the Needs Review and safety-warning paths are demonstrable.
- Non-image payloads raise ``InvalidImage`` — failed inference is never
  silently replaced with a fake success.
"""

from __future__ import annotations

import hashlib
import io
import random
import time

from PIL import Image
from shared.taxonomy import CATEGORIES
from vision_engine.interface import InvalidImage, Prediction

DISCLAIMER = (
    "Mock provider: synthetic, deterministic result for prototype testing — "
    "not a trained model and not a safety certificate."
)

DEVICE_HINTS: dict[str, dict] = {
    "mobile phone": {"key": "device_phone", "cats": ["pcb", "battery", "display", "glass_plastic"]},
    "laptop": {"key": "device_laptop", "cats": ["pcb", "battery", "display"]},
    "television": {"key": "device_tv", "cats": ["display", "pcb", "cable", "glass_plastic"]},
    "phone charger": {"key": "device_charger", "cats": ["pcb", "cable"]},
    "ceiling fan": {"key": "device_fan", "cats": ["copper_motor", "cable"]},
    "desktop computer": {"key": "device_desktop", "cats": ["pcb", "cable"]},
    "set-top box": {"key": "device_stb", "cats": ["pcb", "cable", "glass_plastic"]},
}

# Scenario weights are chosen so hazard, caution, review and ordinary paths all
# appear during demos. random.choices() handles non-1.0 weight sums.
SCENARIO_NAMES = [
    "battery_damaged",
    "battery_review",
    "battery_confident",
    "display_caution",
    "low_conf_review",
    "unknown_review",
    "cable",
    "pcb",
    "copper_motor",
    "glass_plastic",
]
SCENARIO_WEIGHTS = [0.06, 0.08, 0.09, 0.09, 0.12, 0.07, 0.13, 0.13, 0.11, 0.12]

ORDINARY_KEYS = ["cable", "pcb", "copper_motor", "glass_plastic"]

DESCRIPTIONS = {
    "battery": "Battery pack suspected.",
    "battery_damaged": "Battery suspected — possible damage.",
    "display": "Display panel suspected.",
    "cable": "Cable or wire bundle suspected.",
    "pcb": "Printed circuit board suspected.",
    "copper_motor": "Copper coil, transformer or motor suspected.",
    "glass_plastic": "Glass or engineered plastic part suspected.",
    "unknown": "Could not identify this object confidently.",
}


class MockProvider:
    name = "mock"
    model_version = "mock-synthetic-0.1"

    def predict(self, image_bytes: bytes, mode: str = "component") -> Prediction:
        started = time.perf_counter()
        self._validate_image(image_bytes)
        rng = self._rng(image_bytes, mode)
        prediction = self._whole_device(rng) if mode == "whole_device" else self._component(rng)
        prediction.source = self.name
        prediction.model_version = self.model_version
        prediction.metadata["provider"] = self.name
        prediction.metadata["disclaimer"] = DISCLAIMER
        prediction.inference_ms = round((time.perf_counter() - started) * 1000, 2)
        return prediction

    # ------------------------------------------------------------------ #
    @staticmethod
    def _validate_image(image_bytes: bytes) -> None:
        if not image_bytes:
            raise InvalidImage("Empty image payload.")
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                img.load()
        except Exception as exc:  # pillow raises many types; normalise
            raise InvalidImage("Invalid image: cannot decode.") from exc

    @staticmethod
    def _rng(image_bytes: bytes, mode: str) -> random.Random:
        digest = hashlib.sha256(image_bytes + b"|" + mode.encode()).digest()
        return random.Random(digest)

    def _whole_device(self, rng: random.Random) -> Prediction:
        device, info = rng.choice(list(DEVICE_HINTS.items()))
        confidence = round(rng.uniform(0.55, 0.95), 4)
        return Prediction(
            label_key=info["key"],
            label_name=f"Whole device — likely {device}",
            confidence=confidence,
            source=self.name,
            mode="whole_device",
            item_description=f"Looks like a {device}. Hand it over whole; do not open it.",
            top_predictions=[(info["key"], confidence)],
            metadata={
                "device": device,
                "likely_categories": info["cats"],
                "handling": "hand_over_whole",
            },
        )

    def _component(self, rng: random.Random) -> Prediction:
        scenario = rng.choices(SCENARIO_NAMES, weights=SCENARIO_WEIGHTS, k=1)[0]
        flags: list[str] = []

        if scenario == "battery_damaged":
            key, confidence, flags = "battery", round(rng.uniform(0.70, 0.85), 4), ["battery_suspected", "damaged_battery"]
        elif scenario == "battery_review":
            key, confidence, flags = "battery", round(rng.uniform(0.45, 0.70), 4), ["battery_suspected"]
        elif scenario == "battery_confident":
            key, confidence, flags = "battery", round(rng.uniform(0.85, 0.97), 4), ["battery_suspected"]
        elif scenario == "display_caution":
            key, confidence, flags = "display", round(rng.uniform(0.70, 0.95), 4), ["display_unknown_construction"]
        elif scenario == "low_conf_review":
            key, confidence = rng.choice(ORDINARY_KEYS), round(rng.uniform(0.30, 0.65), 4)
        elif scenario == "unknown_review":
            key, confidence = "unknown", round(rng.uniform(0.30, 0.70), 4)
        else:
            key, confidence = scenario, round(rng.uniform(0.82, 0.97), 4)

        return Prediction(
            label_key=key,
            label_name=CATEGORIES[key]["name_en"],
            confidence=confidence,
            source=self.name,
            mode="component",
            item_description=DESCRIPTIONS.get(key, DESCRIPTIONS["unknown"]),
            top_predictions=[(key, confidence)],
            hazard_flags=flags,
            metadata={},
        )
