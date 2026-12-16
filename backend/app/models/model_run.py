from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index
from sqlalchemy.dialects.postgresql import JSONB

from ..extensions import db

_JSON_TYPE = db.JSON().with_variant(JSONB, "postgresql")


class ModelRun(db.Model):
    """Stores ML model training metadata, dataset lineage, and test metrics in PostgreSQL."""

    __tablename__ = "model_runs"
    __table_args__ = (
        CheckConstraint("train_size > 0", name="ck_model_runs_train_size"),
        CheckConstraint("test_size > 0", name="ck_model_runs_test_size"),
        Index("ix_model_runs_active_trained", "is_active", "trained_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(64), nullable=False)
    dataset_version = db.Column(db.String(32), nullable=False)
    dataset_source = db.Column(db.String(64), nullable=False)
    train_size = db.Column(db.Integer, nullable=False)
    test_size = db.Column(db.Integer, nullable=False)
    accuracy = db.Column(db.Float, nullable=False)
    precision_score = db.Column(db.Float, nullable=False)
    recall_score = db.Column(db.Float, nullable=False)
    f1_score = db.Column(db.Float, nullable=False)
    roc_auc = db.Column(db.Float, nullable=False)
    confusion_matrix = db.Column(_JSON_TYPE, nullable=False)
    sql_fetch_ms = db.Column(db.Float, nullable=False, default=0.0)
    training_duration_ms = db.Column(db.Float, nullable=False, default=0.0)
    artifact_path = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=False, index=True)
    trained_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    threat_events = db.relationship("ThreatEvent", back_populates="model_run", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "model_name": self.model_name,
            "dataset_version": self.dataset_version,
            "dataset_source": self.dataset_source,
            "train_size": self.train_size,
            "test_size": self.test_size,
            "accuracy": self.accuracy,
            "precision": self.precision_score,
            "recall": self.recall_score,
            "f1_score": self.f1_score,
            "roc_auc": self.roc_auc,
            "confusion_matrix": self.confusion_matrix,
            "sql_fetch_ms": self.sql_fetch_ms,
            "training_duration_ms": self.training_duration_ms,
            "artifact_path": self.artifact_path,
            "is_active": self.is_active,
            "trained_at": self.trained_at.isoformat() if self.trained_at else None,
        }
