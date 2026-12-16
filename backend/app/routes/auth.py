import logging
import secrets

from flask import Blueprint, current_app, jsonify, request, session
from pydantic import ValidationError

from ..extensions import limiter
from ..schemas import LoginRequestSchema, format_pydantic_errors
from ..security import csrf_required, login_required, verify_analyst_credentials

logger = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/auth/login")
@limiter.limit(lambda: current_app.config["RATELIMIT_LOGIN_LIMIT"])
def login():
    """Analist kullanıcı adı ve parolası ile oturum başlatır.
    ---
    tags:
      - Auth
    summary: Analist oturum açma ve CSRF token üretimi
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/LoginRequest'
    responses:
      200:
        description: Giriş başarılı, HttpOnly oturum çerezi ve CSRF token döndürülür
        schema:
          $ref: '#/definitions/AuthResponse'
      400:
        description: Geçersiz istek gövdesi
        schema:
          $ref: '#/definitions/ErrorResponse'
      401:
        description: Hatalı kullanıcı adı veya parola
        schema:
          $ref: '#/definitions/ErrorResponse'
      429:
        description: Çok fazla başarısız/yoğun giriş denemesi
        schema:
          $ref: '#/definitions/ErrorResponse'
      503:
        description: Sunucu kimlik doğrulama yapılandırması eksik
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Geçerli bir JSON istek gövdesi gönderilmelidir."}), 400

    try:
        validated = LoginRequestSchema.model_validate(payload)
    except ValidationError as exc:
        return (
            jsonify(
                {
                    "error": "Doğrulama hatası: Kullanıcı adı ve parola gereklidir.",
                    "details": format_pydantic_errors(exc),
                }
            ),
            400,
        )

    if not current_app.config.get("ANALYST_PASSWORD_HASH"):
        logger.error("Login rejected: analyst password hash is not configured.")
        return jsonify({"error": "Kimlik doğrulama yapılandırması sunucuda eksik."}), 503

    if not verify_analyst_credentials(validated.username, validated.password):
        logger.warning("Failed analyst login attempt.")
        return jsonify({"error": "Kullanıcı adı veya parola hatalı."}), 401

    session.clear()
    session.permanent = True
    session["user"] = validated.username
    csrf_token = secrets.token_urlsafe(32)
    session["csrf_token"] = csrf_token

    return (
        jsonify(
            {
                "authenticated": True,
                "username": validated.username,
                "csrf_token": csrf_token,
            }
        ),
        200,
    )


@auth_bp.post("/auth/logout")
@login_required
@csrf_required
def logout():
    """Aktif analist oturumunu sonlandırır.
    ---
    tags:
      - Auth
    summary: Oturumu kapatır ve çerez oturumunu temizler
    security:
      - CsrfTokenAuth: []
    responses:
      200:
        description: Oturum sonlandırıldı
        schema:
          $ref: '#/definitions/LogoutResponse'
      401:
        description: Oturum açılmamış
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: CSRF token geçersiz veya eksik
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    session.clear()
    return jsonify({"authenticated": False, "message": "Oturum güvenli şekilde sonlandırıldı."}), 200


@auth_bp.get("/auth/me")
@login_required
def current_user():
    """Aktif oturum bilgisini ve mevcut CSRF token'ı döndürür.
    ---
    tags:
      - Auth
    summary: Aktif oturum durumunu doğrular
    responses:
      200:
        description: Oturum geçerli
        schema:
          $ref: '#/definitions/AuthResponse'
      401:
        description: Oturum açılmamış
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    return (
        jsonify(
            {
                "authenticated": True,
                "username": session["user"],
                "csrf_token": session.get("csrf_token"),
            }
        ),
        200,
    )
