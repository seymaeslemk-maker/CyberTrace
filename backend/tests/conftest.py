"""Isolated pytest fixtures using an in-memory SQLite test database."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.extensions import db, limiter  # noqa: E402

TEST_ANALYST_USER = "test_analyst"
TEST_ANALYST_PASS = "TestPass!2026#Cyber"


@pytest.fixture()
def app():
    """Create a fresh Flask application backed by an isolated in-memory SQLite DB."""
    application = create_app(
        config_overrides={
            "TESTING": True,
            "SECRET_KEY": "pytest-isolated-session-secret-key-0123456789",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "MODEL_ARTIFACT_PATH": str(
                BACKEND_DIR.parent / "ml_model" / "artifacts" / "threat_model.joblib"
            ),
            "ANALYST_USERNAME": TEST_ANALYST_USER,
            "ANALYST_PASSWORD_HASH": generate_password_hash(
                TEST_ANALYST_PASS, method="pbkdf2:sha256"
            ),
            "RATELIMIT_ENABLED": True,
            "RATELIMIT_STORAGE_URI": "memory://",
            "RATELIMIT_LOGIN_LIMIT": "5 per minute",
            "RATELIMIT_PREDICT_LIMIT": "30 per minute",
            "RATELIMIT_LOGS_LIMIT": "120 per minute",
        }
    )
    with application.app_context():
        limiter.reset()
        db.create_all()
        yield application
        limiter.reset()
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Unauthenticated Flask test client bound to the isolated test application."""
    return app.test_client()


@pytest.fixture()
def auth_client(app):
    """Authenticated Flask test client along with its active session CSRF token."""
    test_client = app.test_client()
    res = test_client.post(
        "/api/auth/login",
        json={"username": TEST_ANALYST_USER, "password": TEST_ANALYST_PASS},
    )
    assert res.status_code == 200
    csrf_token = res.get_json()["csrf_token"]
    return test_client, {"X-CSRF-Token": csrf_token}
