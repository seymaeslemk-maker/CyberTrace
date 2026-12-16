"""Authentication, session verification, and CSRF protection helpers."""

from __future__ import annotations

import hmac
from functools import wraps
from typing import Callable

from flask import current_app, jsonify, request, session
from werkzeug.security import check_password_hash


def verify_analyst_credentials(username: str, password: str) -> bool:
    """Verify analyst username and hashed password using constant-time comparison."""
    expected_user = current_app.config.get("ANALYST_USERNAME", "")
    expected_hash = current_app.config.get("ANALYST_PASSWORD_HASH", "")
    if not expected_user or not expected_hash:
        return False

    user_ok = hmac.compare_digest(username, expected_user)
    pass_ok = check_password_hash(expected_hash, password)
    return user_ok and pass_ok


def login_required(view_func: Callable) -> Callable:
    """Require an active authenticated Flask session; otherwise return HTTP 401."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return jsonify({"error": "Kimlik doğrulaması gerekli. Lütfen giriş yapın."}), 401
        return view_func(*args, **kwargs)

    return wrapper


def csrf_required(view_func: Callable) -> Callable:
    """Verify Synchronizer CSRF token in X-CSRF-Token header for state-changing requests."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        expected_token = session.get("csrf_token")
        provided_token = request.headers.get("X-CSRF-Token", "")
        if (
            not expected_token
            or not isinstance(provided_token, str)
            or not provided_token
            or not hmac.compare_digest(provided_token, expected_token)
        ):
            return (
                jsonify(
                    {
                        "error": (
                            "CSRF doğrulaması başarısız. Geçerli X-CSRF-Token başlığı gereklidir."
                        )
                    }
                ),
                403,
            )
        return view_func(*args, **kwargs)

    return wrapper
