"""Model training and artifact persistence script for CyberTrace."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

from .db_pipeline import fetch_splits_from_db, record_model_run_in_db
from .preprocess import (
    DEFAULT_DATASET_PATH,
    FEATURE_COLUMNS,
    FEATURE_LABELS,
    generate_synthetic_dataset,
    preprocess_features,
)

ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "artifacts"
DEFAULT_MODEL_PATH = ARTIFACTS_DIR / "threat_model.joblib"
CANDIDATE_V2_MODEL_PATH = ARTIFACTS_DIR / "threat_model_v2.joblib"
DEFAULT_METADATA_PATH = ARTIFACTS_DIR / "model_metadata.json"
CANDIDATE_V2_METADATA_PATH = ARTIFACTS_DIR / "model_metadata_v2.json"


def _build_classifier(model_type: str, random_state: int) -> Any:
    """Instantiate either XGBoost or RandomForest threat classifier."""
    if model_type == "xgboost":
        try:
            from xgboost import XGBClassifier
        except ImportError as exc:
            raise RuntimeError(
                "xgboost is not installed. Install it or train with --model random_forest."
            ) from exc

        return XGBClassifier(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            eval_metric="logloss",
            random_state=random_state,
        )

    return RandomForestClassifier(
        n_estimators=200,
        max_depth=12,
        min_samples_split=4,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=random_state,
        n_jobs=-1,
    )


def _evaluate_and_bundle(
    classifier: Any,
    model_type: str,
    X_train: Any,
    y_train: Any,
    X_test: Any,
    y_test: Any,
    random_state: int,
    dataset_version: str,
    dataset_source: str,
    sql_fetch_ms: float,
    model_path: str | Path,
    metadata_path: str | Path,
) -> dict[str, Any]:
    """Fit classifier strictly on X_train, evaluate on X_test, and save artifact bundle."""
    t0 = time.perf_counter()
    classifier.fit(X_train, y_train)
    training_duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    y_pred = classifier.predict(X_test)
    y_prob = classifier.predict_proba(X_test)[:, 1]
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1]).tolist()

    metrics = {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred)), 4),
        "recall": round(float(recall_score(y_test, y_pred)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "confusion_matrix": cm,
        "sql_fetch_ms": sql_fetch_ms,
        "training_duration_ms": training_duration_ms,
    }

    background_sample = X_train.sample(
        n=min(200, len(X_train)), random_state=random_state
    ).to_numpy(dtype=float)

    trained_at = datetime.now(timezone.utc).isoformat()
    artifact_bundle = {
        "model": classifier,
        "model_type": model_type,
        "dataset_version": dataset_version,
        "dataset_source": dataset_source,
        "feature_columns": FEATURE_COLUMNS,
        "feature_labels": FEATURE_LABELS,
        "background_data": background_sample,
        "metrics": metrics,
        "trained_at": trained_at,
    }

    out_model_path = Path(model_path)
    out_model_path.parent.mkdir(parents=True, exist_ok=True)
    with out_model_path.open("xb") as stream:
        joblib.dump(artifact_bundle, stream)

    metadata = {
        "model_type": model_type,
        "dataset_version": dataset_version,
        "dataset_source": dataset_source,
        "n_samples": int(len(X_train) + len(X_test)),
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "feature_columns": FEATURE_COLUMNS,
        "feature_labels": FEATURE_LABELS,
        "metrics": metrics,
        "artifact_path": str(out_model_path),
        "trained_at": trained_at,
    }

    out_meta_path = Path(metadata_path)
    out_meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[CyberTrace] Model trained ({model_type}, {dataset_version}) -> {out_model_path}")
    print("[CyberTrace] Evaluation metrics:", json.dumps(metrics))
    print(classification_report(y_test, y_pred, target_names=["benign", "threat"]))

    return metadata


def train_model_from_db(
    database_url: str,
    model_type: str = "random_forest",
    random_state: int = 42,
    model_path: str | Path = CANDIDATE_V2_MODEL_PATH,
    metadata_path: str | Path = CANDIDATE_V2_METADATA_PATH,
    activate: bool = False,
    dataset_version: str = "v2",
) -> dict[str, Any]:
    """Pull train/test splits via SQL from PostgreSQL `network_logs`, train, and log to `model_runs`."""
    if activate or Path(model_path).exists() or Path(metadata_path).exists():
        raise FileExistsError("Yalnızca yeni, etkin olmayan aday dosyaları kullanılabilir.")
    train_df, test_df, fetch_stats = fetch_splits_from_db(database_url, dataset_version)

    X_train, y_train = preprocess_features(train_df)
    X_test, y_test = preprocess_features(test_df)

    classifier = _build_classifier(model_type=model_type, random_state=random_state)
    metadata = _evaluate_and_bundle(
        classifier=classifier,
        model_type=model_type,
        X_train=X_train,
        y_train=y_train,
        X_test=X_test,
        y_test=y_test,
        random_state=random_state,
        dataset_version=dataset_version,
        dataset_source="postgresql:network_logs",
        sql_fetch_ms=fetch_stats["sql_fetch_ms"],
        model_path=model_path,
        metadata_path=metadata_path,
    )

    metrics = metadata["metrics"]
    run_id = record_model_run_in_db(
        database_url,
        run_payload={
            "model_name": model_type,
            "dataset_version": dataset_version,
            "dataset_source": "postgresql:network_logs",
            "train_size": metadata["train_size"],
            "test_size": metadata["test_size"],
            "accuracy": metrics["accuracy"],
            "precision_score": metrics["precision"],
            "recall_score": metrics["recall"],
            "f1_score": metrics["f1_score"],
            "roc_auc": metrics["roc_auc"],
            "confusion_matrix": metrics["confusion_matrix"],
            "sql_fetch_ms": metrics["sql_fetch_ms"],
            "training_duration_ms": metrics["training_duration_ms"],
            "artifact_path": str(model_path),
        },
        activate=activate,
    )
    metadata["model_run_id"] = run_id
    metadata["is_active"] = activate
    metadata["fetch_stats"] = fetch_stats
    metadata["random_state"] = random_state
    metadata["sha256"] = hashlib.sha256(Path(model_path).read_bytes()).hexdigest()
    Path(metadata_path).write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    return metadata


def train_model(
    model_type: str = "random_forest",
    n_samples: int = 5000,
    random_state: int = 42,
    dataset_path: str | Path = DEFAULT_DATASET_PATH,
    model_path: str | Path = DEFAULT_MODEL_PATH,
    metadata_path: str | Path = DEFAULT_METADATA_PATH,
) -> dict[str, Any]:
    """Legacy standalone CSV trainer kept for offline reproducibility."""
    if any(Path(path).exists() for path in (dataset_path, model_path, metadata_path)):
        raise FileExistsError("V1 dosyaları korunuyor.")
    df = generate_synthetic_dataset(
        n_samples=n_samples,
        random_state=random_state,
        save_path=dataset_path,
    )
    X, y = preprocess_features(df)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=random_state, stratify=y
    )

    classifier = _build_classifier(model_type=model_type, random_state=random_state)
    return _evaluate_and_bundle(
        classifier=classifier,
        model_type=model_type,
        X_train=X_train,
        y_train=y_train,
        X_test=X_test,
        y_test=y_test,
        random_state=random_state,
        dataset_version="v1_csv",
        dataset_source=str(dataset_path),
        sql_fetch_ms=0.0,
        model_path=model_path,
        metadata_path=metadata_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Train CyberTrace threat detection model.")
    parser.add_argument(
        "--source",
        choices=["postgres", "csv"],
        default="postgres",
        help="Training data source (default: postgres).",
    )
    parser.add_argument(
        "--model",
        choices=["random_forest", "xgboost"],
        default="random_forest",
        help="Classifier algorithm to train (default: random_forest).",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=5000,
        help="Number of synthetic logs for legacy CSV mode.",
    )
    args = parser.parse_args()

    if args.source == "postgres":
        db_url = os.getenv("DATABASE_URL")
        if not db_url:
            raise RuntimeError("DATABASE_URL environment variable is required for --source postgres.")
        train_model_from_db(database_url=db_url, model_type=args.model)
    else:
        train_model(model_type=args.model, n_samples=args.samples)


if __name__ == "__main__":
    main()
