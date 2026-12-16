"""Run only against the isolated ct_test database restored from a V1 backup."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app import create_app
from app.db_migration import ensure_schema_migrated
from app.extensions import db
from conftest import TEST_ANALYST_PASS, TEST_ANALYST_USER
from test_api import VALID_BENIGN_FEATURES

# No fallback to the application's DATABASE_URL.
URL = "postgresql+psycopg2://postgres@ct21a-postgres/ct_test"
pytestmark = pytest.mark.skipif(
    os.getenv("CT_TEST_POSTGRES") != "1", reason="Requires isolated V1 restore"
)


def start_app(url):
    return create_app(config_overrides={
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": url,
        "ANALYST_USERNAME": TEST_ANALYST_USER,
        "ANALYST_PASSWORD_HASH": generate_password_hash(TEST_ANALYST_PASS),
    })


def snapshot(conn):
    # Preserve raw JSON text as well as every original column.
    return conn.execute(text("""
        SELECT id, source_ip, destination_ip, prediction_label, is_threat,
               threat_probability, threat_probability_percent, risk_level,
               model_type, explanation_method, base_value, input_features::text,
               feature_contributions::text, created_at
        FROM threat_events ORDER BY id
    """)).all()


def check_schema(conn):
    inspector = inspect(conn)
    for table in db.metadata.sorted_tables:
        name = table.name
        assert inspector.get_pk_constraint(name)["constrained_columns"] == ["id"]
        assert {c["name"]: c["nullable"] for c in inspector.get_columns(name)} == {
            col.name: col.nullable for col in table.columns
        }
        indexes = {tuple(i["column_names"]) for i in inspector.get_indexes(name)}
        for index in table.indexes:
            assert tuple(index.columns.keys()) in indexes
        checks = {c["name"] for c in inspector.get_check_constraints(name)}
        assert all(c.name in checks for c in table.constraints if isinstance(c, db.CheckConstraint))

    keys = inspector.get_foreign_keys("threat_events")
    assert len(keys) == 2
    for key in keys:
        parent = {"source_log_id": "network_logs", "model_run_id": "model_runs"}
        assert parent[key["constrained_columns"][0]] == key["referred_table"]
        assert key["referred_columns"] == ["id"]
        assert key["options"]["ondelete"] == "SET NULL"


def test_upgrade_v1_twice():
    engine = create_engine(URL)
    with engine.connect() as conn:
        before = snapshot(conn)
        assert before
    app = start_app(URL)
    with app.app_context():
        for attempt in range(2):
            if attempt:
                ensure_schema_migrated()
            with db.engine.connect() as conn:
                check_schema(conn)
                assert snapshot(conn) == before
                assert conn.scalar(text("""
                    SELECT count(*) FROM threat_events
                    WHERE model_run_id IS NOT NULL OR source_log_id IS NOT NULL
                """)) == 0
                for table in ("model_runs", "network_logs"):
                    assert conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0
                for column in ("model_run_id", "source_log_id"):
                    with pytest.raises(IntegrityError), conn.begin_nested():
                        conn.execute(text(f"UPDATE threat_events SET {column} = -1"))


def test_failed_upgrade_rolls_back():
    engine = create_engine(URL)
    schema = "rollback_test_" + uuid4().hex
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"CREATE TABLE {schema}.threat_events (id int PRIMARY KEY, source_log_id int)"))
        conn.execute(text(f"INSERT INTO {schema}.threat_events VALUES (1, -1)"))
    with pytest.raises(IntegrityError):
        start_app(URL + "?options=-csearch_path%3D" + schema)
    inspector = inspect(engine)
    assert inspector.get_table_names(schema=schema) == ["threat_events"]
    columns = inspector.get_columns("threat_events", schema=schema)
    assert [c["name"] for c in columns] == ["id", "source_log_id"]


def test_clean_start_and_dashboard():
    engine = create_engine(URL)
    schema = "dashboard_test_" + uuid4().hex
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    app = start_app(URL + "?options=-csearch_path%3D" + schema)
    with app.app_context(), app.test_client() as client:
        check_schema(db.session.connection())
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/logs").status_code == 401
        login = client.post("/api/auth/login", json={
            "username": TEST_ANALYST_USER, "password": TEST_ANALYST_PASS
        })
        assert login.status_code == 200
        headers = {"X-CSRF-Token": login.get_json()["csrf_token"]}
        assert client.get("/api/auth/me").status_code == 200
        result = client.post("/api/predict", headers=headers, json={
            "source_ip": "192.0.2.1", "destination_ip": "192.0.2.2",
            "features": VALID_BENIGN_FEATURES, "explanation_method": "shap"
        })
        assert result.status_code == 201
        logs = client.get("/api/logs").get_json()
        assert logs["total"] == 1 and logs["summary"]
        assert client.get("/api/logs/1").status_code == 200
        assert client.post("/api/auth/logout", headers=headers).status_code == 200
