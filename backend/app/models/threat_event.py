from datetime import datetime, timezone

from ..extensions import db


class ThreatEvent(db.Model):
    """Stores analyzed network/session logs, threat predictions, and XAI explanations."""

    __tablename__ = "threat_events"

    id = db.Column(db.Integer, primary_key=True)
    source_ip = db.Column(db.String(64), nullable=False, default="0.0.0.0", index=True)
    destination_ip = db.Column(db.String(64), nullable=False, default="0.0.0.0")
    prediction_label = db.Column(db.String(32), nullable=False, index=True)
    is_threat = db.Column(db.Boolean, nullable=False, default=False, index=True)
    threat_probability = db.Column(db.Float, nullable=False)
    threat_probability_percent = db.Column(db.Float, nullable=False)
    risk_level = db.Column(db.String(16), nullable=False, index=True)
    model_type = db.Column(db.String(32), nullable=True)
    explanation_method = db.Column(db.String(16), nullable=False, default="shap")
    base_value = db.Column(db.Float, nullable=True)
    input_features = db.Column(db.JSON, nullable=False)
    feature_contributions = db.Column(db.JSON, nullable=False)
    model_run_id = db.Column(
        db.Integer,
        db.ForeignKey("model_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_log_id = db.Column(
        db.Integer,
        db.ForeignKey("network_logs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    model_run = db.relationship("ModelRun", back_populates="threat_events")
    source_log = db.relationship("NetworkLog", back_populates="threat_events")

    def to_dict(self) -> dict:
        """Serialize the database record into an API-ready dictionary."""
        return {
            "id": self.id,
            "source_ip": self.source_ip,
            "destination_ip": self.destination_ip,
            "prediction": self.prediction_label,
            "is_threat": self.is_threat,
            "threat_probability": self.threat_probability,
            "threat_probability_percent": self.threat_probability_percent,
            "risk_level": self.risk_level,
            "model_type": self.model_type,
            "explanation_method": self.explanation_method,
            "base_value": self.base_value,
            "input_features": self.input_features,
            "feature_contributions": self.feature_contributions,
            "model_run_id": self.model_run_id,
            "source_log_id": self.source_log_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
