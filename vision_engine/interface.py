"""Prediction dataclass shared by every inference provider."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class Prediction:
    """One inference result.

    ``decision`` is set by the safety policy (``vision_engine.safety``):
      - ``propose``        — confident, non-hazardous; ask the user to confirm
      - ``needs_review``   — ambiguous / low confidence / unsupported; human review
      - ``hazard_warning`` — possible hazardous material; conservative warning,
                             confirmation only with explicit acknowledgement
    """

    label_key: str
    label_name: str
    confidence: float
    source: str  # "mock" | "heuristic" | "trained" | "manual"
    mode: str  # "whole_device" | "component"
    item_description: Optional[str] = None
    top_predictions: List[Tuple[str, float]] = field(default_factory=list)
    boxes: List[Dict[str, Any]] = field(default_factory=list)
    hazard_flags: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)  # i18n message keys
    needs_review: bool = False
    review_reason: Optional[str] = None
    decision: str = "needs_review"
    model_version: str = "unknown"
    inference_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class InferenceError(RuntimeError):
    """Raised when a provider cannot produce a prediction.

    Callers must surface this as a manual-review path — never silently
    substitute a fake successful result.
    """


class InvalidImage(ValueError):
    """Raised when the payload is not a decodable image."""
