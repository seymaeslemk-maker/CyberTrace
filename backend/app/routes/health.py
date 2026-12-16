import logging

from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from ..extensions import db, limiter

logger = logging.getLogger(__name__)
health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
@limiter.exempt
def health_check():
    """Sistem, PostgreSQL bağlantısı ve ML model hazırlık durumunu kontrol eder.
    ---
    tags:
      - System
    summary: Sistem ve veritabanı sağlık kontrolü
    responses:
      200:
        description: Tüm servisler sağlıklı ve kullanıma hazır
        schema:
          $ref: '#/definitions/HealthResponse'
      503:
        description: Veritabanı veya ML modeli hazır değil
        schema:
          $ref: '#/definitions/HealthResponse'
    """
    db_status = "ok"
    try:
        db.session.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Health check database failure (%s)", type(exc).__name__)
        db_status = "unavailable"

    ml_service = current_app.extensions.get("ml_service")
    model_ready = bool(ml_service and ml_service.ensure_loaded())

    is_healthy = db_status == "ok" and model_ready
    status_code = 200 if is_healthy else 503

    return (
        jsonify(
            {
                "status": "ok" if is_healthy else "degraded",
                "database": db_status,
                "ml_model_ready": model_ready,
            }
        ),
        status_code,
    )
