"""SortAI vision engine — provider-based inference behind a stable interface.

Contract:  predict(image, mode) -> Prediction

Providers live in ``vision_engine.providers``. The mock provider ships now so
the UI and workflows can be built and demonstrated; a heuristic provider and a
trained model can be added later without touching UI or marketplace logic.
The backend always records and displays which source produced a prediction
(``mock`` / ``heuristic`` / ``trained`` / ``manual``) so a synthetic result can
never be mistaken for real model output.
"""

from vision_engine.interface import Prediction
from vision_engine.providers.mock import MockProvider

_REGISTRY = {"mock": MockProvider}


def get_provider(name: str | None = None):
    key = (name or "mock").lower()
    if key not in _REGISTRY:
        raise ValueError(
            f"Unknown inference provider '{key}'. Available: {sorted(_REGISTRY)}"
        )
    return _REGISTRY[key]()


def predict_image(
    image_bytes: bytes, mode: str = "component", provider: str | None = None
) -> Prediction:
    """Top-level entry point: run inference, then apply the safety policy."""
    from vision_engine.safety import evaluate

    prediction = get_provider(provider).predict(image_bytes, mode)
    return evaluate(prediction)


__all__ = ["Prediction", "MockProvider", "get_provider", "predict_image"]
