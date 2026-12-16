import logging

from flask import Blueprint, current_app, jsonify, request
from pydantic import ValidationError

from ..extensions import db, limiter
from ..models import ThreatEvent, NetworkLog
from ..schemas import PredictRequestSchema, format_pydantic_errors
from ..security import csrf_required, login_required

logger = logging.getLogger(__name__)
predict_bp = Blueprint("predict", __name__)


@predict_bp.post("/predict")
@limiter.limit(lambda: current_app.config["RATELIMIT_PREDICT_LIMIT"])
@login_required
@csrf_required
def predict_threat():
    """Tekil log verisi için tehdit tahmini ve SHAP/LIME açıklaması üretir.
    ---
    tags:
      - Prediction
    summary: Tekil log verisi için tehdit tahmini ve SHAP/LIME açıklaması üretir
    security:
      - CsrfTokenAuth: []
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/PredictRequest'
    responses:
      201:
        description: Analiz tamamlandı ve PostgreSQL veritabanına kaydedildi
        schema:
          $ref: '#/definitions/ThreatEventResponse'
      400:
        description: Geçersiz istek gövdesi, eksik/hatalı alan veya geçersiz IP adresi
        schema:
          $ref: '#/definitions/ErrorResponse'
      401:
        description: Kimlik doğrulaması gerekli
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: CSRF doğrulaması başarısız
        schema:
          $ref: '#/definitions/ErrorResponse'
      429:
        description: İstek sınırı aşıldı
        schema:
          $ref: '#/definitions/ErrorResponse'
      500:
        description: Sunucu veya model hatası
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Geçerli bir JSON istek gövdesi gönderilmelidir."}), 400

    return analyze(payload)


@predict_bp.post("/network-logs/<int:log_id>/analyze")
@limiter.limit(lambda: current_app.config["RATELIMIT_PREDICT_LIMIT"])
@login_required
@csrf_required
def analyze_source(log_id):
    """PostgreSQL test kaydını sunucuda okuyup analiz et.
    ---
    tags: [Prediction]
    security:
      - CsrfTokenAuth: []
    parameters:
      - {name: log_id, in: path, type: integer, required: true}
      - name: body
        in: body
        schema:
          $ref: '#/definitions/SampleAnalysis'
    responses:
      201:
        description: Analiz kaydedildi
        schema:
          $ref: '#/definitions/ThreatEventResponse'
      400:
        description: Geçersiz istek
        schema:
          $ref: '#/definitions/ErrorResponse'
      401:
        description: Oturum gerekli
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: CSRF doğrulaması başarısız
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: Kayıt bulunamadı
        schema:
          $ref: '#/definitions/ErrorResponse'
      429:
        description: İstek sınırı aşıldı
        schema:
          $ref: '#/definitions/ErrorResponse'
      500:
        description: Sunucu hatası
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    body = request.get_json(silent=True) if request.data else {}
    if not isinstance(body, dict) or set(body) - {"explanation_method"}:
        return jsonify(error="Yalnızca açıklama yöntemi gönderilebilir."), 400
    source = db.session.get(NetworkLog, log_id) if 0 < log_id <= 2147483647 else None
    if not source or source.dataset_version != "v2" or source.split_type != "test":
        return jsonify(error="V2 test kaydı bulunamadı."), 404
    return analyze({"features": source.to_features_dict(), **body}, source.id)


def analyze(payload, source_id=None):
    try:
        validated = PredictRequestSchema.model_validate(payload)
    except ValidationError as exc:
        return (
            jsonify(
                {
                    "error": "Doğrulama hatası: Gönderilen veriler geçersiz.",
                    "details": format_pydantic_errors(exc),
                }
            ),
            400,
        )

    ml_service = current_app.extensions.get("ml_service")
    if ml_service is None:
        return jsonify({"error": "Tahmin servisi şu anda kullanılamıyor."}), 500

    features_dict = validated.features.model_dump()

    try:
        result = ml_service.predict_and_explain(
            features=features_dict,
            method=validated.explanation_method,
        )
    except FileNotFoundError:
        logger.error("Prediction failed: model artifact missing.")
        return jsonify({"error": "Makine öğrenmesi modeli bulunamadı veya yüklenemedi."}), 500
    except Exception as exc:
        logger.error("Prediction error (%s)", type(exc).__name__)
        return jsonify({"error": "Tahmin işlemi sırasında sunucu hatası oluştu."}), 500

    event = ThreatEvent(
        source_log_id=source_id,
        model_run_id=ml_service.run_id,
        source_ip=validated.source_ip,
        destination_ip=validated.destination_ip,
        prediction_label=result["prediction"],
        is_threat=result["is_threat"],
        threat_probability=result["threat_probability"],
        threat_probability_percent=result["threat_probability_percent"],
        risk_level=result["risk_level"],
        model_type=result.get("model_type"),
        explanation_method=result["explanation_method"],
        base_value=result.get("base_value"),
        input_features=result["input_features"],
        feature_contributions=result["feature_contributions"],
    )

    try:
        db.session.add(event)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error("Database persistence error (%s)", type(exc).__name__)
        return jsonify({"error": "Analiz sonucu veritabanına kaydedilemedi."}), 500

    return jsonify(event.to_dict()), 201
