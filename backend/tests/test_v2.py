"""Run only against the disposable PostgreSQL service used by the schema tests."""

import hashlib
import os
from uuid import uuid4

import joblib
import pytest
from sqlalchemy import create_engine, text
from sklearn.metrics import confusion_matrix

from app.extensions import db
from app import models
from ml_model.src.db_pipeline import seed_network_logs_v2, fetch_splits_from_db, validate_split
from ml_model.src.preprocess import FEATURE_COLUMNS, preprocess_features
from ml_model.src.train import train_model_from_db

pytestmark = pytest.mark.skipif(os.getenv("CT_TEST_POSTGRES") != "1", reason="isolated PostgreSQL only")


@pytest.fixture()
def engine():
    url = "postgresql+psycopg2://postgres@ct21a-postgres/ct_test"
    schema = "ml_" + uuid4().hex
    with create_engine(url).begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    engine = create_engine(url + "?options=-csearch_path%3D" + schema)
    db.metadata.create_all(engine)
    seed_network_logs_v2(engine)
    return engine


def test_resume_and_version_filter(engine):
    with engine.begin() as conn:
        conn.execute(text("UPDATE network_logs SET dataset_version='other' WHERE id=1"))
    assert seed_network_logs_v2(engine)["inserted_count"] == 1
    assert seed_network_logs_v2(engine)["inserted_count"] == 0
    train, test, stats = fetch_splits_from_db(engine)
    assert (len(train), len(test), stats["cross_split_duplicate_features"]) == (4000, 1000, 0)
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM network_logs")) == 5001


def test_conflicting_import(engine):
    with engine.begin() as conn:
        conn.execute(text("UPDATE network_logs SET attack_type='conflict' WHERE id=1"))
    with pytest.raises(ValueError):
        seed_network_logs_v2(engine)
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM network_logs")) == 5000


def test_reject_bad_values_and_leakage(engine):
    train, _, _ = fetch_splits_from_db(engine)
    for value in (float("nan"), float("inf"), -1):
        with pytest.raises(ValueError):
            validate_split(train.assign(packet_size_bytes=value))
    fields = ", ".join(FEATURE_COLUMNS)
    with engine.begin() as conn:
        conn.execute(text(f"""UPDATE network_logs SET ({fields}) =
            (SELECT {fields} FROM network_logs WHERE split_type='train' LIMIT 1)
            WHERE id=(SELECT min(id) FROM network_logs WHERE split_type='test')"""))
    with pytest.raises(ValueError, match="çakışıyor"):
        fetch_splits_from_db(engine)


def test_candidate(engine, tmp_path):
    model = tmp_path / "candidate.joblib"
    meta = tmp_path / "candidate.json"
    result = train_model_from_db(engine, model_path=model, metadata_path=meta)
    bundle = joblib.load(model)
    assert result["sha256"] == hashlib.sha256(model.read_bytes()).hexdigest()
    assert list(bundle["model"].feature_names_in_) == FEATURE_COLUMNS
    _, test, _ = fetch_splits_from_db(engine)
    x, y = preprocess_features(test)
    with engine.connect() as conn:
        row = conn.execute(text("SELECT * FROM model_runs")).mappings().one()
    assert row["id"] == result["model_run_id"] and not row["is_active"]
    assert row["artifact_path"] == str(model)
    assert row["confusion_matrix"] == confusion_matrix(y, bundle["model"].predict(x)).tolist()
    for key, value in bundle["metrics"].items():
        assert row[{"precision":"precision_score", "recall":"recall_score"}.get(key, key)] == value
    with pytest.raises(FileExistsError):
        train_model_from_db(engine, model_path=model, metadata_path=meta)
