"""Explainable AI (SHAP & LIME) module for CyberTrace threat predictions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap

from .preprocess import FEATURE_COLUMNS, FEATURE_LABELS, FEATURE_SPECS, prepare_features

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "artifacts" / "threat_model.joblib"
_INT_FEATURES = {spec["name"] for spec in FEATURE_SPECS if spec.get("dtype") == "int"}

SCORE_INTERPRETATION_NOTE = (
    "Model risk skoru kalibre edilmemiş göreceli güven skorudur; "
    "kesin gerçek dünya saldırı olasılığı olarak yorumlanmamalıdır."
)
IMPACT_INTERPRETATION_NOTE = (
    "impact_percent değerleri, özellik katkılarının mutlak büyüklükleri içindeki göreceli "
    "payını gösterir; özelliğin riski artırdığı mı yoksa azalttığı mı direction alanıyla izlenir."
)


def _format_value(feature_name: str, raw_val: Any) -> int | float:
    """Format feature values as int or rounded float for clean JSON serialization."""
    if feature_name in _INT_FEATURES:
        return int(round(float(raw_val)))
    return round(float(raw_val), 4)


def _classify_risk_level(probability: float) -> str:
    """Map model risk score [0, 1] to a human-readable severity tier."""
    if probability >= 0.85:
        return "critical"
    if probability >= 0.65:
        return "high"
    if probability >= 0.40:
        return "medium"
    return "low"


class ThreatExplainer:
    """Predicts threat risk score and computes feature-level relative impacts via SHAP/LIME."""

    def __init__(
        self,
        model: Any,
        feature_names: list[str] | None = None,
        feature_labels: dict[str, str] | None = None,
        background_data: np.ndarray | None = None,
        model_type: str = "random_forest",
        dataset_version: str = "unknown",
    ) -> None:
        self.model = model
        self.feature_names = feature_names or list(FEATURE_COLUMNS)
        self.feature_labels = feature_labels or dict(FEATURE_LABELS)
        self.background_data = background_data
        self.model_type = model_type
        self.dataset_version = dataset_version
        self._shap_explainer = shap.TreeExplainer(self.model)
        self._lime_explainer: Any = None

    @classmethod
    def from_artifact(cls, artifact_path: str | Path = DEFAULT_MODEL_PATH) -> ThreatExplainer:
        """Load a trained model artifact bundle from disk and initialize ThreatExplainer."""
        path = Path(artifact_path)
        if not path.exists():
            raise FileNotFoundError(
                f"Model artifact not found at {path}. Run `python -m ml_model.src.train` first."
            )

        bundle = joblib.load(path)
        if isinstance(bundle, dict) and "model" in bundle:
            merged_labels = {**bundle.get("feature_labels", {}), **FEATURE_LABELS}
            return cls(
                model=bundle["model"],
                feature_names=bundle.get("feature_columns", FEATURE_COLUMNS),
                feature_labels=merged_labels,
                background_data=bundle.get("background_data"),
                model_type=bundle.get("model_type", "random_forest"),
                dataset_version=bundle.get("dataset_version", "v1_csv"),
            )

        return cls(model=bundle)

    def _get_lime_explainer(self) -> Any:
        if self.background_data is None:
            raise ValueError("LIME explanation requires background_data from training artifacts.")
        if self._lime_explainer is None:
            from lime.lime_tabular import LimeTabularExplainer

            self._lime_explainer = LimeTabularExplainer(
                training_data=self.background_data,
                feature_names=self.feature_names,
                class_names=["benign", "threat"],
                mode="classification",
                random_state=42,
            )
        return self._lime_explainer

    def _extract_threat_shap_vector(self, instance_df: Any) -> tuple[np.ndarray, float]:
        """Extract 1D SHAP vector and expected base value for the positive (threat) class."""
        raw_shap = self._shap_explainer.shap_values(instance_df)

        if isinstance(raw_shap, list):
            target_array = np.asarray(raw_shap[1] if len(raw_shap) > 1 else raw_shap[0])
            shap_vector = target_array[0]
        else:
            arr = np.asarray(raw_shap)
            if arr.ndim == 3:
                class_idx = 1 if arr.shape[2] > 1 else 0
                shap_vector = arr[0, :, class_idx]
            elif arr.ndim == 2:
                shap_vector = arr[0]
            else:
                shap_vector = arr

        expected = self._shap_explainer.expected_value
        if isinstance(expected, (list, tuple, np.ndarray)):
            expected_arr = np.asarray(expected).ravel()
            base_value = float(expected_arr[1] if len(expected_arr) > 1 else expected_arr[0])
        else:
            base_value = float(expected)

        return np.asarray(shap_vector, dtype=float).ravel(), base_value

    def _build_contributions(
        self,
        row_values: dict[str, Any],
        scores: list[float],
        score_key: str,
    ) -> tuple[list[dict[str, Any]], dict[str, float]]:
        """Normalize attribution scores into sorted relative percentage impacts separated by direction."""
        total_abs = float(sum(abs(s) for s in scores))
        contributions: list[dict[str, Any]] = []
        increasing_pct = 0.0
        decreasing_pct = 0.0

        for idx, feature_name in enumerate(self.feature_names):
            score = float(scores[idx])
            impact_pct = (abs(score) / total_abs * 100.0) if total_abs > 0.0 else 0.0
            if score > 1e-6:
                direction = "increases_threat"
                increasing_pct += impact_pct
            elif score < -1e-6:
                direction = "decreases_threat"
                decreasing_pct += impact_pct
            else:
                direction = "neutral"

            contributions.append(
                {
                    "feature": feature_name,
                    "label": self.feature_labels.get(feature_name, feature_name),
                    "value": _format_value(feature_name, row_values[feature_name]),
                    score_key: round(score, 6),
                    "impact_percent": round(impact_pct, 2),
                    "direction": direction,
                }
            )

        contributions.sort(key=lambda item: item["impact_percent"], reverse=True)
        summary = {
            "increasing_impact_percent": round(increasing_pct, 2),
            "decreasing_impact_percent": round(decreasing_pct, 2),
        }
        return contributions, summary

    def explain_with_shap(self, log_data: dict[str, Any]) -> dict[str, Any]:
        """Predict threat risk score for a single log and return SHAP relative impacts."""
        instance_df = prepare_features(log_data, self.feature_names)
        threat_score = float(self.model.predict_proba(instance_df)[0][1])
        is_threat = threat_score >= 0.5

        shap_vector, base_value = self._extract_threat_shap_vector(instance_df)
        row_values = instance_df.iloc[0].to_dict()
        contributions, direction_summary = self._build_contributions(
            row_values=row_values,
            scores=[float(x) for x in shap_vector],
            score_key="shap_value",
        )

        return {
            "prediction": "threat" if is_threat else "benign",
            "is_threat": bool(is_threat),
            "threat_probability": round(threat_score, 4),
            "threat_probability_percent": round(threat_score * 100.0, 2),
            "risk_level": _classify_risk_level(threat_score),
            "base_value": round(base_value, 6),
            "explanation_method": "shap",
            "model_type": self.model_type,
            "dataset_version": self.dataset_version,
            "feature_contributions": contributions,
            "attribution_summary": direction_summary,
            "score_interpretation": SCORE_INTERPRETATION_NOTE,
            "impact_interpretation": IMPACT_INTERPRETATION_NOTE,
            "input_features": {k: _format_value(k, v) for k, v in row_values.items()},
        }

    def explain_with_lime(self, log_data: dict[str, Any], num_features: int | None = None) -> dict[str, Any]:
        """Compute LIME local surrogate feature weights and relative percentage impacts."""
        lime_explainer = self._get_lime_explainer()
        instance_df = prepare_features(log_data, self.feature_names)
        threat_score = float(self.model.predict_proba(instance_df)[0][1])
        is_threat = threat_score >= 0.5

        k = num_features or len(self.feature_names)
        exp = lime_explainer.explain_instance(
            data_row=instance_df.iloc[0].to_numpy(dtype=float),
            predict_fn=lambda arr: self.model.predict_proba(
                pd.DataFrame(arr, columns=self.feature_names)
            ),
            num_features=k,
        )

        local_weights = dict(exp.local_exp.get(1, []))
        row_values = instance_df.iloc[0].to_dict()
        contributions, direction_summary = self._build_contributions(
            row_values=row_values,
            scores=[float(local_weights.get(idx, 0.0)) for idx in range(len(self.feature_names))],
            score_key="lime_weight",
        )

        return {
            "prediction": "threat" if is_threat else "benign",
            "is_threat": bool(is_threat),
            "threat_probability": round(threat_score, 4),
            "threat_probability_percent": round(threat_score * 100.0, 2),
            "risk_level": _classify_risk_level(threat_score),
            "explanation_method": "lime",
            "model_type": self.model_type,
            "dataset_version": self.dataset_version,
            "feature_contributions": contributions,
            "attribution_summary": direction_summary,
            "score_interpretation": SCORE_INTERPRETATION_NOTE,
            "impact_interpretation": IMPACT_INTERPRETATION_NOTE,
            "input_features": {k_name: _format_value(k_name, v) for k_name, v in row_values.items()},
        }

    def explain(self, log_data: dict[str, Any], method: str = "shap") -> dict[str, Any]:
        """Dispatch explanation request to SHAP (default) or LIME."""
        normalized = method.strip().lower()
        if normalized == "lime":
            return self.explain_with_lime(log_data)
        return self.explain_with_shap(log_data)

    def explain_json(self, log_data: dict[str, Any], method: str = "shap") -> str:
        """Return the prediction and explanation payload formatted as a JSON string."""
        return json.dumps(self.explain(log_data, method=method), indent=2, ensure_ascii=False)
