from __future__ import annotations

import logging
import os
import secrets

from flasgger import Swagger
from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Config
from .extensions import db, limiter, migrate
from .services.ml_service import MLService
from .swagger import SWAGGER_CONFIG, SWAGGER_TEMPLATE

logger = logging.getLogger(__name__)


def _register_error_handlers(app: Flask) -> None:
    """Ensure API errors never leak raw stack traces or internal server details."""

    @app.errorhandler(400)
    def handle_bad_request(_exc):
        return jsonify({"error": "Geçersiz istek."}), 400

    @app.errorhandler(404)
    def handle_not_found(_exc):
        return jsonify({"error": "İstenen kaynak bulunamadı."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_exc):
        return jsonify({"error": "Bu HTTP metodu bu uç nokta için desteklenmiyor."}), 405

    @app.errorhandler(429)
    def handle_rate_limit(_exc):
        return (
            jsonify(
                {
                    "error": (
                        "Çok fazla istek gönderildi. Lütfen kısa bir süre bekleyip tekrar deneyin."
                    )
                }
            ),
            429,
        )

    @app.errorhandler(500)
    def handle_internal_error(exc):
        logger.error("Unhandled internal server error (%s)", type(exc).__name__)
        return jsonify({"error": "Sunucu içi bir hata oluştu."}), 500


def create_app(config_class: type = Config, config_overrides: dict | None = None) -> Flask:
    """Application factory for the CyberTrace Flask backend."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    if config_overrides:
        app.config.update(config_overrides)

    if not app.config.get("SECRET_KEY"):
        if os.getenv("FLASK_ENV") == "production" and not app.config.get("TESTING"):
            raise RuntimeError(
                "SECRET_KEY ortam değişkeni üretim ortamında tüm Gunicorn worker'ları için zorunludur."
            )
        app.config["SECRET_KEY"] = secrets.token_hex(32)

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)  # type: ignore[assignment]

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", [])}},
        supports_credentials=True,
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )
    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    # Register MLService using configured artifact path
    ml_service = MLService(model_path=app.config.get("MODEL_ARTIFACT_PATH"))
    app.extensions["ml_service"] = ml_service


    # Register all tables before creating or upgrading the schema.
    from .db_migration import ensure_schema_migrated
    from . import models  # noqa: F401
    from .routes import register_routes

    register_routes(app)
    _register_error_handlers(app)

    Swagger(app, config=SWAGGER_CONFIG, template=SWAGGER_TEMPLATE)

    with app.app_context():
        ensure_schema_migrated()
        if not app.testing and not app.config.get("BOOTSTRAP"):
            if os.getenv("ACTIVE_MODEL"):
                from .services.runtime import configure
                configure(app)
            else:
                ml_service.ensure_loaded()

    return app
