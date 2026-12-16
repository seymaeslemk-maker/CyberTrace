"""Prepare artifacts once before Gunicorn, then verify the selected model per worker."""
import hashlib
import json
import os
from pathlib import Path

import joblib
from sqlalchemy import select

from ..extensions import db
from ..models import ModelRun
from .ml_service import MLService, _ensure_project_root_on_path

_ensure_project_root_on_path()
from ml_model.src.db_pipeline import fetch_splits_from_db, seed_network_logs_v2
from ml_model.src.preprocess import FEATURE_COLUMNS, preprocess_features
from ml_model.src.report_v2 import evaluate
from ml_model.src.train import ARTIFACTS_DIR, DEFAULT_MODEL_PATH, train_model, train_model_from_db

V2_DIR = ARTIFACTS_DIR / "v2_candidate"
MODEL = V2_DIR / "threat_model_v2.joblib"
META = V2_DIR / "model_metadata_v2.json"


def verify_candidate():
    meta = json.loads(META.read_text())
    row = db.session.get(ModelRun, meta["model_run_id"])
    if not row or meta["sha256"] != hashlib.sha256(MODEL.read_bytes()).hexdigest():
        raise RuntimeError("V2 kaydı veya dosya özeti uyuşmuyor")
    bundle = joblib.load(MODEL)
    details = row.to_dict()
    if not (
        row.model_name == meta["model_type"] == bundle["model_type"] == "random_forest"
        and row.dataset_version == meta["dataset_version"] == bundle["dataset_version"] == "v2"
        and row.dataset_source == meta["dataset_source"] == bundle["dataset_source"] == "postgresql:network_logs"
        and row.artifact_path == meta["artifact_path"] == str(MODEL)
        and row.train_size == meta["train_size"] and row.test_size == meta["test_size"]
        and meta["trained_at"] == bundle["trained_at"]
        and FEATURE_COLUMNS == meta["feature_columns"] == bundle["feature_columns"]
        and list(bundle["model"].feature_names_in_) == FEATURE_COLUMNS
        and bundle["metrics"] == meta["metrics"]
        and all(details[k] == v for k, v in meta["metrics"].items())
    ):
        raise RuntimeError("V2 model, metadata ve eğitim kaydı uyuşmuyor")
    return row


def prepare():
    version = os.environ["ACTIVE_MODEL"]
    if version not in ("v1", "v2"):
        raise ValueError("ACTIVE_MODEL v1 veya v2 olmalı")
    if version == "v2":
        seed_network_logs_v2(db.engine)
        if not MODEL.exists() and not META.exists():
            if db.session.scalar(select(ModelRun.id).filter_by(dataset_version="v2")):
                raise RuntimeError("Kayıt var, V2 dosyalarını yedekten geri yükleyin")
            train_model_from_db(db.engine, model_path=MODEL, metadata_path=META)
        selected = verify_candidate()
    else:
        selected = None

    # A fresh clone also needs a V1 baseline for comparison and rollback.
    if not DEFAULT_MODEL_PATH.exists():
        train_model(dataset_path=ARTIFACTS_DIR / "baseline.csv")
    MLService(DEFAULT_MODEL_PATH).get_explainer()
    if selected:
        MLService(MODEL).get_explainer()
        comparison(selected)
    for run in db.session.scalars(select(ModelRun)):
        run.is_active = run is selected
    db.session.commit()


def comparison(row):
    train, test, _ = fetch_splits_from_db(db.engine)
    if len(train) != row.train_size or len(test) != row.test_size:
        raise RuntimeError("V2 veri sayıları uyuşmuyor")
    x, y = preprocess_features(test)
    scores = {key: evaluate(joblib.load(path)["model"], x, y)
              for key, path in (("v1", DEFAULT_MODEL_PATH), ("v2", MODEL))}
    if any(row.to_dict()[key] != value for key, value in scores["v2"].items()):
        raise RuntimeError("Ortak test sonuçları uyuşmuyor")
    return scores


def configure(app):
    version = os.environ["ACTIVE_MODEL"]
    active = db.session.execute(select(ModelRun).filter_by(is_active=True)).scalar_one_or_none()
    if version not in ("v1", "v2") or (version == "v2") != bool(active):
        raise RuntimeError("Etkin model ve PostgreSQL durumu uyuşmuyor")
    service = MLService(MODEL if active else DEFAULT_MODEL_PATH)
    if active:
        if verify_candidate().id != active.id:
            raise RuntimeError("Etkin model kimliği uyuşmuyor")
        service.run_id = active.id
    if META.exists() and MODEL.exists():
        try:
            candidate = verify_candidate()
            service.comparison = comparison(candidate)
            service.candidate_id = candidate.id
        except Exception:
            if active:
                raise
            app.logger.warning("V1 çalışıyor, V2 karşılaştırması doğrulanamadı.")
    service.get_explainer()
    app.extensions["ml_service"] = service
