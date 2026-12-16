from flask import Blueprint, current_app, jsonify
from sqlalchemy import func, select

from ..extensions import db, limiter
from ..models import ModelRun, NetworkLog
from ..security import login_required

performance_bp = Blueprint("performance", __name__)


@performance_bp.get("/model/metrics")
@limiter.limit(lambda: current_app.config["RATELIMIT_LOGS_LIMIT"])
@login_required
def metrics():
    """PostgreSQL eğitim kaydı ve ortak test sonuçları.
    ---
    tags: [Model]
    summary: V2 metrikleri ve aktif model (oturum gerekir)
    responses:
      200:
        description: Başarılı
        schema:
          $ref: '#/definitions/ModelMetrics'
      401:
        description: Oturum gerekli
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
      503:
        description: Model durumu değişti
        schema:
          $ref: '#/definitions/ErrorResponse'
      500:
        description: Sunucu hatası
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    service = current_app.extensions["ml_service"]
    run_id = getattr(service, "candidate_id", None) or service.run_id
    run = db.session.get(ModelRun, run_id) if run_id else db.session.scalar(
        select(ModelRun).filter_by(dataset_version="v2").order_by(ModelRun.id.desc()))
    if run is None:
        return jsonify(error="V2 eğitim kaydı bulunamadı."), 404
    if run.is_active != (service.run_id == run.id):
        return jsonify(error="Model durumu değişti. Backend yeniden başlatılmalı."), 503
    counts = dict(db.session.execute(
        select(NetworkLog.is_threat, func.count()).filter_by(dataset_version=run.dataset_version)
        .group_by(NetworkLog.is_threat)).all())
    result = run.to_dict()
    result.pop("artifact_path")
    return jsonify(**result, model_version=run.dataset_version, active_version="v2" if service.run_id else "v1",
                   distribution={"normal": counts.get(0, 0), "threat": counts.get(1, 0)},
                   comparison=getattr(service, "comparison", None))


@performance_bp.get("/network-logs")
@limiter.limit(lambda: current_app.config["RATELIMIT_LOGS_LIMIT"])
@login_required
def samples():
    """Etiketsiz V2 test örneklerini listele.
    ---
    tags: [Model]
    summary: İlk 30 V2 test örneği (oturum gerekir)
    responses:
      200:
        description: Başarılı
        schema:
          $ref: '#/definitions/SampleList'
      401:
        description: Oturum gerekli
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
    rows = db.session.scalars(select(NetworkLog).filter_by(
        dataset_version="v2", split_type="test").order_by(NetworkLog.id).limit(30))
    return jsonify(items=[{"id": row.id, "features": row.to_features_dict()} for row in rows])
