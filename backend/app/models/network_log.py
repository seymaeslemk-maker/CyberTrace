from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index

from ..extensions import db


class NetworkLog(db.Model):
    """Stores labeled network/session logs in PostgreSQL used for ML training & evaluation."""

    __tablename__ = "network_logs"
    __table_args__ = (
        CheckConstraint("failed_login_attempts >= 0", name="ck_network_logs_failed_logins"),
        CheckConstraint("packet_size_bytes >= 0", name="ck_network_logs_packet_size"),
        CheckConstraint("connection_duration_sec >= 0", name="ck_network_logs_duration"),
        CheckConstraint("unusual_port_access IN (0, 1)", name="ck_network_logs_unusual_port"),
        CheckConstraint("data_transfer_kbps >= 0", name="ck_network_logs_transfer"),
        CheckConstraint("request_frequency_per_min >= 0", name="ck_network_logs_req_freq"),
        CheckConstraint("unique_dst_ports >= 0", name="ck_network_logs_unique_ports"),
        CheckConstraint("off_hours_activity IN (0, 1)", name="ck_network_logs_off_hours"),
        CheckConstraint("is_threat IN (0, 1)", name="ck_network_logs_is_threat"),
        CheckConstraint("split_type IN ('train', 'test')", name="ck_network_logs_split_type"),
        Index("ix_network_logs_split_threat", "split_type", "is_threat"),
    )

    id = db.Column(db.Integer, primary_key=True)
    failed_login_attempts = db.Column(db.Integer, nullable=False)
    packet_size_bytes = db.Column(db.Float, nullable=False)
    connection_duration_sec = db.Column(db.Float, nullable=False)
    unusual_port_access = db.Column(db.SmallInteger, nullable=False)
    data_transfer_kbps = db.Column(db.Float, nullable=False)
    request_frequency_per_min = db.Column(db.Float, nullable=False)
    unique_dst_ports = db.Column(db.Integer, nullable=False)
    off_hours_activity = db.Column(db.SmallInteger, nullable=False)
    is_threat = db.Column(db.SmallInteger, nullable=False, index=True)
    attack_type = db.Column(db.String(32), nullable=False, default="benign")
    dataset_version = db.Column(db.String(16), nullable=False, default="v2")
    split_type = db.Column(db.String(10), nullable=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    threat_events = db.relationship("ThreatEvent", back_populates="source_log", lazy="dynamic")

    def to_features_dict(self) -> dict:
        """Return the 8 behavioral model input features for inference."""
        return {
            "failed_login_attempts": int(self.failed_login_attempts),
            "packet_size_bytes": float(self.packet_size_bytes),
            "connection_duration_sec": float(self.connection_duration_sec),
            "unusual_port_access": int(self.unusual_port_access),
            "data_transfer_kbps": float(self.data_transfer_kbps),
            "request_frequency_per_min": float(self.request_frequency_per_min),
            "unique_dst_ports": int(self.unique_dst_ports),
            "off_hours_activity": int(self.off_hours_activity),
        }

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            **self.to_features_dict(),
            "is_threat": int(self.is_threat),
            "attack_type": self.attack_type,
            "dataset_version": self.dataset_version,
            "split_type": self.split_type,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
