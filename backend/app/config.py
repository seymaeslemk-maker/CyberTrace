import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_MODEL_PATH = str(_PROJECT_ROOT / "ml_model" / "artifacts" / "threat_model.joblib")


def _normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs explicitly use the installed psycopg2 driver."""
    if not url:
        return ""
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def _parse_origins(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


class Config:
    """Base configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY", "")
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.getenv("DATABASE_URL", "")) or None
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MODEL_ARTIFACT_PATH = os.getenv("MODEL_ARTIFACT_PATH") or _DEFAULT_MODEL_PATH

    # Analyst authentication (username + Werkzeug password hash from environment)
    ANALYST_USERNAME = os.getenv("ANALYST_USERNAME", "analyst")
    ANALYST_PASSWORD_HASH = os.getenv("ANALYST_PASSWORD_HASH", "")

    # Session cookie security
    SESSION_COOKIE_NAME = "cybertrace_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").strip().lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # CORS allowed origins
    CORS_ORIGINS = _parse_origins(
        os.getenv("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    )

    # In-memory rate limiting (per-process when running multiple Gunicorn workers)
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True
    RATELIMIT_ENABLED = True
    RATELIMIT_LOGIN_LIMIT = os.getenv("RATELIMIT_LOGIN_LIMIT", "5 per minute")
    RATELIMIT_PREDICT_LIMIT = os.getenv("RATELIMIT_PREDICT_LIMIT", "30 per minute")
    RATELIMIT_LOGS_LIMIT = os.getenv("RATELIMIT_LOGS_LIMIT", "120 per minute")

    SWAGGER = {
        "title": "CyberTrace API",
        "uiversion": 3,
        "specs_route": "/apidocs/",
        "auth": "{}",
    }
