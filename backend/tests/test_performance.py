"""Protected routes, provenance and V2 scoring on an isolated database."""
import json
import os
from pathlib import Path

import pytest
from sqlalchemy import select
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import NetworkLog, ThreatEvent
from conftest import TEST_ANALYST_PASS, TEST_ANALYST_USER
from test_api import VALID_BENIGN_FEATURES


@pytest.mark.parametrize("path", ["/api/model/metrics", "/api/network-logs", "/api/network-logs/1/analyze"])
def test_private_routes(client, path):
    response = client.post(path, json={}) if path.endswith("analyze") else client.get(path)
    assert response.status_code == 401


def test_empty_metrics(auth_client):
    client, _ = auth_client
    assert client.get("/api/model/metrics").status_code == 404


def test_source_restrictions(auth_client):
    client, headers = auth_client
    path = "/api/network-logs/1/analyze"
    assert client.post(path, json={}).status_code == 403
    assert client.post(path, headers=headers, json={"is_threat": 1}).status_code == 400
    assert client.post(path, headers=headers, json={}).status_code == 404


@pytest.fixture(scope="module")
def restored():
    if os.getenv("CT_TEST_RESTORED") != "1":
        pytest.skip("Requires a disposable 2.1B restore and corresponding artifacts")
    from app.services.runtime import prepare, configure
    app = create_app(config_overrides={
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "postgresql+psycopg2://postgres@ct21a-postgres/ct_v2",
        "ANALYST_USERNAME": TEST_ANALYST_USER,
        "ANALYST_PASSWORD_HASH": generate_password_hash(TEST_ANALYST_PASS),
    })
    with app.app_context(), app.test_client() as client, pytest.MonkeyPatch.context() as env:
        env.setenv("ACTIVE_MODEL", "v2")
        prepare()
        configure(app)
        login = client.post("/api/auth/login", json={"username": TEST_ANALYST_USER, "password": TEST_ANALYST_PASS})
        yield app, client, {"X-CSRF-Token": login.get_json()["csrf_token"]}


def test_live_metrics(restored):
    app, client, _ = restored
    result = client.get("/api/model/metrics").get_json()
    assert result["is_active"] and result["id"] == app.extensions["ml_service"].run_id
    assert result["accuracy"] == result["comparison"]["v2"]["accuracy"]
    assert "artifact_path" not in result
    assert sum(result["distribution"].values()) == result["test_size"] + result["train_size"]


def test_postgres_source(restored):
    app, client, headers = restored
    sample = client.get("/api/network-logs").get_json()["items"][0]
    assert len(sample["features"]) == 8 and "is_threat" not in sample["features"]
    result = client.post(f"/api/network-logs/{sample['id']}/analyze", headers=headers, json={})
    assert result.status_code == 201
    event = db.session.get(ThreatEvent, result.get_json()["id"])
    assert event.source_log.id == sample["id"] and event.model_run.is_active
    assert event.input_features == event.source_log.to_features_dict()
    train = db.session.scalar(select(NetworkLog.id).filter_by(split_type="train"))
    assert client.post(f"/api/network-logs/{train}/analyze", headers=headers, json={}).status_code == 404


@pytest.mark.parametrize("case", ["Normal", "Şüpheli", "Sınır"])
@pytest.mark.parametrize("method", ["shap", "lime"])
def test_manual_v2(restored, case, method):
    app, client, headers = restored
    example = json.loads(Path("/examples.json").read_text())["cases"][case]
    # pandas exported integer fields as floats in the academic report.
    for field in ("failed_login_attempts", "unique_dst_ports", "off_hours_activity", "unusual_port_access"):
        value = example["features"][field]
        assert int(value) == value
        example["features"][field] = int(value)
    result = client.post("/api/predict", headers=headers,
                         json={"features": example["features"], "explanation_method": method})
    assert result.status_code == 201
    data = result.get_json()
    assert data["model_run_id"] == app.extensions["ml_service"].run_id
    assert data["source_log_id"] is None and data["explanation_method"] == method
    assert abs(data["threat_probability"] - example["score"]) < 0.000051
    parts = data["feature_contributions"]
    assert len(parts) == 8
    if method == "shap":
        assert abs(data["base_value"] + sum(p["shap_value"] for p in parts) - example["score"]) < 0.000051


def test_rollback_and_return(restored, monkeypatch):
    from app.services.runtime import prepare, configure
    app, client, headers = restored
    for version in ("v1", "v2"):
        monkeypatch.setenv("ACTIVE_MODEL", version)
        prepare()
        configure(app)
        result = client.get("/api/model/metrics").get_json()
        assert result["active_version"] == version
        data = client.post("/api/predict", headers=headers, json={"features": VALID_BENIGN_FEATURES}).get_json()
        assert data["model_run_id"] == (None if version == "v1" else result["id"])
