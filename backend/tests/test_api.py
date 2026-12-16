"""Automated API security, auth, CSRF, rate limit, validation, and XAI tests."""

from __future__ import annotations

import copy
import json

import pytest

from app.extensions import db
from app.models import ThreatEvent
from tests.conftest import TEST_ANALYST_PASS, TEST_ANALYST_USER

VALID_THREAT_FEATURES = {
    "failed_login_attempts": 18,
    "packet_size_bytes": 340.0,
    "connection_duration_sec": 3.5,
    "unusual_port_access": 1,
    "data_transfer_kbps": 210.0,
    "request_frequency_per_min": 145.0,
    "unique_dst_ports": 2,
    "off_hours_activity": 1,
}

VALID_BENIGN_FEATURES = {
    "failed_login_attempts": 0,
    "packet_size_bytes": 510.0,
    "connection_duration_sec": 18.25,
    "unusual_port_access": 0,
    "data_transfer_kbps": 95.5,
    "request_frequency_per_min": 14.0,
    "unique_dst_ports": 2,
    "off_hours_activity": 0,
}


# ---------------------------------------------------------------------------
# Health & Swagger UI
# ---------------------------------------------------------------------------


def test_health_returns_200_when_healthy_without_auth(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data == {"status": "ok", "database": "ok", "ml_model_ready": True}


def test_health_returns_503_when_model_unavailable(app, client):
    ml_service = app.extensions["ml_service"]
    original_path = ml_service.model_path
    try:
        ml_service.model_path = original_path.parent / "nonexistent_model.joblib"
        res = client.get("/api/health")
        assert res.status_code == 503
        data = res.get_json()
        assert data["status"] == "degraded"
        assert data["ml_model_ready"] is False
    finally:
        ml_service.model_path = original_path


def test_health_returns_503_when_database_fails(app, client, monkeypatch):
    def broken_execute(*_args, **_kwargs):
        raise RuntimeError("sensitive internal db connection string secret")

    monkeypatch.setattr(db.session, "execute", broken_execute)
    res = client.get("/api/health")
    assert res.status_code == 503
    data = res.get_json()
    assert data["status"] == "degraded"
    assert data["database"] == "unavailable"
    assert "sensitive" not in json.dumps(data)


def test_swagger_ui_has_valid_auth_config_and_security_spec(client):
    res_html = client.get("/apidocs/")
    assert res_html.status_code == 200
    html = res_html.data.decode("utf-8")
    assert "let auth_config = None;" not in html
    assert "let auth_config = {};" in html

    res_spec = client.get("/apispec_1.json")
    assert res_spec.status_code == 200
    spec = res_spec.get_json()
    assert "CsrfTokenAuth" in spec["securityDefinitions"]
    assert "/api/auth/login" in spec["paths"]
    assert "/api/auth/logout" in spec["paths"]
    assert "/api/auth/me" in spec["paths"]


# ---------------------------------------------------------------------------
# Authentication, Session Cookies, CSRF, Logout, Rate Limiting & CORS
# ---------------------------------------------------------------------------


def test_unauthenticated_requests_to_protected_endpoints_return_401(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/logout").status_code == 401
    assert client.post("/api/predict", json={"features": VALID_BENIGN_FEATURES}).status_code == 401
    assert client.get("/api/logs").status_code == 401
    assert client.get("/api/logs/1").status_code == 401


def test_login_with_valid_credentials_sets_secure_cookie_and_csrf(app, client):
    res = client.post(
        "/api/auth/login",
        json={"username": TEST_ANALYST_USER, "password": TEST_ANALYST_PASS},
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["authenticated"] is True
    assert data["username"] == TEST_ANALYST_USER
    assert isinstance(data["csrf_token"], str) and len(data["csrf_token"]) >= 20

    set_cookie_header = res.headers.get("Set-Cookie", "")
    assert "cybertrace_session=" in set_cookie_header
    assert "HttpOnly" in set_cookie_header
    assert "SameSite=Lax" in set_cookie_header

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["username"] == TEST_ANALYST_USER


def test_login_with_invalid_password_or_username_returns_401(client):
    res_bad_pass = client.post(
        "/api/auth/login",
        json={"username": TEST_ANALYST_USER, "password": "wrong-password"},
    )
    assert res_bad_pass.status_code == 401
    assert "hatalı" in res_bad_pass.get_json()["error"].lower()

    res_bad_user = client.post(
        "/api/auth/login",
        json={"username": "unknown_user", "password": TEST_ANALYST_PASS},
    )
    assert res_bad_user.status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_csrf_protection_blocks_missing_or_invalid_token_on_state_changes(auth_client):
    test_client, _csrf_headers = auth_client

    res_missing = test_client.post(
        "/api/predict",
        json={"features": VALID_BENIGN_FEATURES},
    )
    assert res_missing.status_code == 403
    assert "csrf" in res_missing.get_json()["error"].lower()

    res_invalid = test_client.post(
        "/api/predict",
        headers={"X-CSRF-Token": "forged-token"},
        json={"features": VALID_BENIGN_FEATURES},
    )
    assert res_invalid.status_code == 403

    res_logout_no_csrf = test_client.post("/api/auth/logout")
    assert res_logout_no_csrf.status_code == 403


def test_logout_terminates_session_and_revokes_api_access(auth_client):
    test_client, csrf_headers = auth_client

    res_logout = test_client.post("/api/auth/logout", headers=csrf_headers)
    assert res_logout.status_code == 200
    assert res_logout.get_json()["authenticated"] is False

    assert test_client.get("/api/auth/me").status_code == 401
    assert test_client.get("/api/logs").status_code == 401
    assert (
        test_client.post(
            "/api/predict",
            headers=csrf_headers,
            json={"features": VALID_BENIGN_FEATURES},
        ).status_code
        == 401
    )


def test_login_rate_limiting_returns_429_when_exceeded(client):
    for _ in range(5):
        res = client.post(
            "/api/auth/login",
            json={"username": TEST_ANALYST_USER, "password": "wrong-password"},
        )
        assert res.status_code == 401

    res_limited = client.post(
        "/api/auth/login",
        json={"username": TEST_ANALYST_USER, "password": "wrong-password"},
    )
    assert res_limited.status_code == 429
    assert "fazla istek" in res_limited.get_json()["error"].lower()


def test_predict_rate_limiting_returns_429_when_exceeded(app, auth_client):
    test_client, csrf_headers = auth_client
    app.config["RATELIMIT_PREDICT_LIMIT"] = "2 per minute"

    for _ in range(2):
        r = test_client.post(
            "/api/predict",
            headers=csrf_headers,
            json={"features": VALID_BENIGN_FEATURES},
        )
        assert r.status_code == 201

    r_limited = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={"features": VALID_BENIGN_FEATURES},
    )
    assert r_limited.status_code == 429


def test_cors_allows_configured_origin_and_blocks_unknown_origin(client):
    allowed = client.get("/api/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert allowed.headers.get("Access-Control-Allow-Origin") == "http://127.0.0.1:5173"
    assert allowed.headers.get("Access-Control-Allow-Credentials") == "true"

    blocked = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert blocked.headers.get("Access-Control-Allow-Origin") is None


# ---------------------------------------------------------------------------
# Prediction, SHAP/LIME, Validation & Logs (Authenticated)
# ---------------------------------------------------------------------------


def test_predict_valid_benign_log_and_persists(app, auth_client):
    test_client, csrf_headers = auth_client
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={
            "source_ip": "10.0.4.112",
            "destination_ip": "10.0.15.20",
            "explanation_method": "shap",
            "features": VALID_BENIGN_FEATURES,
        },
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["prediction"] == "benign"
    assert data["is_threat"] is False
    assert data["explanation_method"] == "shap"
    with app.app_context():
        assert ThreatEvent.query.count() == 1


def test_predict_valid_threat_log_shap(app, auth_client):
    test_client, csrf_headers = auth_client
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={
            "source_ip": "185.220.101.42",
            "destination_ip": "2001:db8::1",
            "explanation_method": "shap",
            "features": VALID_THREAT_FEATURES,
        },
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["prediction"] == "threat"
    assert data["is_threat"] is True
    assert data["risk_level"] == "critical"
    assert data["explanation_method"] == "shap"
    assert len(data["feature_contributions"]) == 8
    total_pct = sum(item["impact_percent"] for item in data["feature_contributions"])
    assert 99.8 <= total_pct <= 100.2
    transfer_item = next(
        item for item in data["feature_contributions"] if item["feature"] == "data_transfer_kbps"
    )
    assert "(kbps)" in transfer_item["label"]
    with app.app_context():
        assert ThreatEvent.query.count() == 1


def test_predict_valid_threat_log_lime(app, auth_client):
    test_client, csrf_headers = auth_client
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={
            "source_ip": "185.220.101.42",
            "destination_ip": "10.0.15.20",
            "explanation_method": "lime",
            "features": VALID_THREAT_FEATURES,
        },
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["prediction"] == "threat"
    assert data["explanation_method"] == "lime"
    assert len(data["feature_contributions"]) == 8
    assert all("lime_weight" in item for item in data["feature_contributions"])
    with app.app_context():
        assert ThreatEvent.query.count() == 1


def test_predict_rejects_missing_feature_without_saving(app, auth_client):
    test_client, csrf_headers = auth_client
    incomplete = copy.deepcopy(VALID_BENIGN_FEATURES)
    del incomplete["connection_duration_sec"]

    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={"features": incomplete},
    )
    assert res.status_code == 400
    data = res.get_json()
    assert "features.connection_duration_sec" in data["details"]
    with app.app_context():
        assert ThreatEvent.query.count() == 0


@pytest.mark.parametrize(
    "field_name,bad_value",
    [
        ("failed_login_attempts", -1),
        ("unique_dst_ports", -3),
        ("packet_size_bytes", -0.5),
        ("connection_duration_sec", -12.0),
        ("data_transfer_kbps", -100.0),
        ("request_frequency_per_min", -5.0),
    ],
)
def test_predict_rejects_negative_numbers_without_saving(
    app, auth_client, field_name, bad_value
):
    test_client, csrf_headers = auth_client
    features = copy.deepcopy(VALID_BENIGN_FEATURES)
    features[field_name] = bad_value
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={"features": features},
    )
    assert res.status_code == 400
    data = res.get_json()
    assert f"features.{field_name}" in data["details"]
    with app.app_context():
        assert ThreatEvent.query.count() == 0


@pytest.mark.parametrize(
    "field_name,decimal_val",
    [
        ("failed_login_attempts", 2.5),
        ("failed_login_attempts", 2.0),
        ("unique_dst_ports", 3.7),
        ("unusual_port_access", 1.0),
        ("off_hours_activity", 0.5),
    ],
)
def test_predict_rejects_decimals_on_integer_fields(
    app, auth_client, field_name, decimal_val
):
    test_client, csrf_headers = auth_client
    features = copy.deepcopy(VALID_BENIGN_FEATURES)
    features[field_name] = decimal_val
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={"features": features},
    )
    assert res.status_code == 400
    assert f"features.{field_name}" in res.get_json()["details"]
    with app.app_context():
        assert ThreatEvent.query.count() == 0


@pytest.mark.parametrize(
    "field_name,bad_ip",
    [
        ("source_ip", "999.999.999.999"),
        ("source_ip", "not-an-ip"),
        ("source_ip", ""),
        ("destination_ip", "<script>alert(1)</script>"),
        ("destination_ip", None),
    ],
)
def test_predict_rejects_invalid_ip_addresses(app, auth_client, field_name, bad_ip):
    test_client, csrf_headers = auth_client
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={
            field_name: bad_ip,
            "features": VALID_BENIGN_FEATURES,
        },
    )
    assert res.status_code == 400
    assert field_name in res.get_json()["details"]
    with app.app_context():
        assert ThreatEvent.query.count() == 0


@pytest.mark.parametrize(
    "field_name,bad_value",
    [
        ("failed_login_attempts", True),
        ("unusual_port_access", True),
        ("off_hours_activity", False),
        ("connection_duration_sec", True),
        ("packet_size_bytes", None),
        ("data_transfer_kbps", "invalid_text"),
        ("request_frequency_per_min", "15"),
        ("unusual_port_access", 2),
    ],
)
def test_predict_rejects_boolean_null_and_text_values(
    app, auth_client, field_name, bad_value
):
    test_client, csrf_headers = auth_client
    features = copy.deepcopy(VALID_BENIGN_FEATURES)
    features[field_name] = bad_value
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={"features": features},
    )
    assert res.status_code == 400
    assert f"features.{field_name}" in res.get_json()["details"]
    with app.app_context():
        assert ThreatEvent.query.count() == 0


def test_predict_rejects_nan_and_infinity_values(app, auth_client):
    test_client, csrf_headers = auth_client
    raw_body = json.dumps(
        {
            "features": {
                **VALID_BENIGN_FEATURES,
                "connection_duration_sec": float("nan"),
                "data_transfer_kbps": float("inf"),
            }
        }
    )
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        data=raw_body,
        content_type="application/json",
    )
    assert res.status_code == 400
    details = res.get_json()["details"]
    assert "features.connection_duration_sec" in details
    assert "features.data_transfer_kbps" in details
    with app.app_context():
        assert ThreatEvent.query.count() == 0


@pytest.mark.parametrize("bad_method", ["gradcam", "", None, 123])
def test_predict_rejects_invalid_explanation_method(app, auth_client, bad_method):
    test_client, csrf_headers = auth_client
    res = test_client.post(
        "/api/predict",
        headers=csrf_headers,
        json={
            "explanation_method": bad_method,
            "features": VALID_BENIGN_FEATURES,
        },
    )
    assert res.status_code == 400
    assert "explanation_method" in res.get_json()["details"]
    with app.app_context():
        assert ThreatEvent.query.count() == 0


@pytest.mark.parametrize(
    "query_string,expected_key",
    [
        ("page=abc", "page"),
        ("page=0", "page"),
        ("per_page=0", "per_page"),
        ("per_page=101", "per_page"),
        ("prediction=unknown", "prediction"),
        ("risk_level=extreme", "risk_level"),
    ],
)
def test_logs_rejects_invalid_query_parameters(auth_client, query_string, expected_key):
    test_client, _csrf_headers = auth_client
    res = test_client.get(f"/api/logs?{query_string}")
    assert res.status_code == 400
    data = res.get_json()
    assert expected_key in data["details"]


def test_logs_valid_filtering_and_detail(auth_client):
    test_client, csrf_headers = auth_client
    test_client.post(
        "/api/predict", headers=csrf_headers, json={"features": VALID_THREAT_FEATURES}
    )
    test_client.post(
        "/api/predict", headers=csrf_headers, json={"features": VALID_BENIGN_FEATURES}
    )

    res_all = test_client.get("/api/logs?page=1&per_page=10")
    assert res_all.status_code == 200
    payload = res_all.get_json()
    assert payload["total"] == 2
    assert payload["summary"] == {
        "total_events": 2,
        "threat_count": 1,
        "benign_count": 1,
        "critical_count": 1,
    }

    res_threat = test_client.get("/api/logs?prediction=threat&risk_level=critical")
    assert res_threat.status_code == 200
    assert res_threat.get_json()["total"] == 1
    assert test_client.get("/api/logs/1").status_code == 200
    assert test_client.get("/api/logs/999").status_code == 404
