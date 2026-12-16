import logging

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import case, func

from ..extensions import db, limiter
from ..models import ThreatEvent
from ..schemas import validate_logs_query_params
from ..security import login_required

logger = logging.getLogger(__name__)
logs_bp = Blueprint("logs", __name__)


@logs_bp.get("/logs")
@limiter.limit(lambda: current_app.config["RATELIMIT_LOGS_LIMIT"])
@login_required
def list_logs():
    """Geçmiş tehdit analizlerini sayfalı ve filtreli olarak listeler.
    ---
    tags:
      - Logs
    summary: Geçmiş tehdit analizlerini sayfalı olarak listeler
    parameters:
      - name: page
        in: query
        type: integer
        required: false
        default: 1
        description: Sayfa numarası (en az 1)
      - name: per_page
        in: query
        type: integer
        required: false
        default: 20
        description: Sayfa başına kayıt sayısı (1-100 arası)
      - name: prediction
        in: query
        type: string
        required: false
        enum: [threat, benign]
        description: Tahmin sonucuna göre filtreleme
      - name: risk_level
        in: query
        type: string
        required: false
        enum: [low, medium, high, critical]
        description: Risk seviyesine göre filtreleme
    responses:
      200:
        description: Geçmiş analiz kayıtları ve özet istatistikler
        schema:
          $ref: '#/definitions/LogsListResponse'
      400:
        description: Geçersiz sayfalama veya filtre parametresi
        schema:
          $ref: '#/definitions/ErrorResponse'
      401:
        description: Kimlik doğrulaması gerekli
        schema:
          $ref: '#/definitions/ErrorResponse'
      429:
        description: İstek sınırı aşıldı
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    params, errors = validate_logs_query_params(request.args)
    if errors:
        return (
            jsonify(
                {
                    "error": "Geçersiz sorgu parametreleri.",
                    "details": errors,
                }
            ),
            400,
        )

    query = ThreatEvent.query
    if params["prediction"]:
        query = query.filter(ThreatEvent.prediction_label == params["prediction"])
    if params["risk_level"]:
        query = query.filter(ThreatEvent.risk_level == params["risk_level"])

    pagination = query.order_by(ThreatEvent.created_at.desc(), ThreatEvent.id.desc()).paginate(
        page=params["page"], per_page=params["per_page"], error_out=False
    )

    counts_row = db.session.query(
        func.count(ThreatEvent.id),
        func.coalesce(func.sum(case((ThreatEvent.is_threat.is_(True), 1), else_=0)), 0),
        func.coalesce(func.sum(case((ThreatEvent.risk_level == "critical", 1), else_=0)), 0),
    ).one()

    total_events = int(counts_row[0] or 0)
    threat_count = int(counts_row[1] or 0)
    critical_count = int(counts_row[2] or 0)

    return (
        jsonify(
            {
                "items": [item.to_dict() for item in pagination.items],
                "total": pagination.total,
                "page": pagination.page,
                "per_page": pagination.per_page,
                "pages": pagination.pages,
                "summary": {
                    "total_events": total_events,
                    "threat_count": threat_count,
                    "benign_count": total_events - threat_count,
                    "critical_count": critical_count,
                },
            }
        ),
        200,
    )


@logs_bp.get("/logs/<int:event_id>")
@limiter.limit(lambda: current_app.config["RATELIMIT_LOGS_LIMIT"])
@login_required
def get_log_detail(event_id: int):
    """Belirli bir analiz kaydının detayını getirir.
    ---
    tags:
      - Logs
    summary: Belirli bir analiz kaydının detayını getirir
    parameters:
      - name: event_id
        in: path
        type: integer
        required: true
        description: ThreatEvent kayıt ID'si
    responses:
      200:
        description: Analiz kaydı bulundu
        schema:
          $ref: '#/definitions/ThreatEventResponse'
      401:
        description: Kimlik doğrulaması gerekli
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
    """
    event = db.session.get(ThreatEvent, event_id)
    if event is None:
        return jsonify({"error": f"id={event_id} numaralı analiz kaydı bulunamadı."}), 404
    return jsonify(event.to_dict()), 200
