"""Service layer bridging Flask routes and the CyberTrace ML/XAI pipeline."""

from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _ensure_project_root_on_path() -> None:
    """Ensure the repository root containing `ml_model` is importable."""
    project_root = str(Path(__file__).resolve().parents[3])
    if project_root not in sys.path:
        sys.path.insert(0, project_root)


class MLService:
    """Loads the trained ThreatExplainer artifact and serves SHAP/LIME explanations."""

    def __init__(self, model_path: str | Path | None = None) -> None:
        default_path = Path(__file__).resolve().parents[3] / "ml_model" / "artifacts" / "threat_model.joblib"
        self.model_path = Path(model_path) if model_path else default_path
        self.run_id: int | None = None
        self._explainer: Any = None
        self._lock = threading.Lock()

    def get_explainer(self) -> Any:
        """Lazily load and cache ThreatExplainer from the trained joblib bundle."""
        if self._explainer is None:
            with self._lock:
                if self._explainer is None:
                    _ensure_project_root_on_path()
                    from ml_model.src.explain import ThreatExplainer

                    self._explainer = ThreatExplainer.from_artifact(self.model_path)
        return self._explainer

    @property
    def is_loaded(self) -> bool:
        return self._explainer is not None

    def model_available(self) -> bool:
        """Return True if the trained artifact exists on disk."""
        return self.model_path.exists()

    def ensure_loaded(self) -> bool:
        """Verify the artifact exists and is successfully loaded into memory."""
        if not self.model_path.exists():
            return False
        try:
            self.get_explainer()
            return True
        except Exception as exc:
            logger.error("Failed to load ML model artifact (%s)", type(exc).__name__)
            return False

    def predict_and_explain(self, features: dict[str, Any], method: str = "shap") -> dict[str, Any]:
        """Run threat classification and SHAP/LIME feature impact calculation."""
        explainer = self.get_explainer()
        return explainer.explain(features, method=method)
