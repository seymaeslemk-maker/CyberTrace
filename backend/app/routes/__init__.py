from flask import Flask

from .performance import performance_bp
from .auth import auth_bp
from .health import health_bp
from .logs import logs_bp
from .predict import predict_bp


def register_routes(app: Flask) -> None:
    """Register all API blueprints."""
    app.register_blueprint(performance_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(predict_bp, url_prefix="/api")
    app.register_blueprint(logs_bp, url_prefix="/api")
