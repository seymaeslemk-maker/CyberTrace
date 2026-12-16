"""Centralized Pydantic request & query validation schemas for CyberTrace API."""

from __future__ import annotations

import ipaddress
import math
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

ALLOWED_PREDICTIONS = {"threat", "benign"}
ALLOWED_RISK_LEVELS = {"low", "medium", "high", "critical"}
ALLOWED_METHODS = {"shap", "lime"}


def _validate_non_negative_int(value: Any, field_label: str) -> int:
    """Strictly validate non-negative integers, rejecting booleans, strings, floats, and nulls."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_label} yalnızca tam sayı (integer) olmalıdır.")
    if value < 0:
        raise ValueError(f"{field_label} negatif olamaz (0 veya daha büyük olmalıdır).")
    return value


def _validate_binary_flag(value: Any, field_label: str) -> int:
    """Strictly validate binary 0 or 1 flags, rejecting booleans and other types."""
    if isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1):
        raise ValueError(f"{field_label} yalnızca 0 veya 1 tam sayısı olmalıdır.")
    return value


def _validate_non_negative_number(value: Any, field_label: str) -> float:
    """Strictly validate finite non-negative numbers (int or float), rejecting bool/NaN/inf."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_label} geçerli bir sayısal değer olmalıdır.")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{field_label} sonlu bir sayı olmalıdır (NaN veya Infinity olamaz).")
    if num < 0.0:
        raise ValueError(f"{field_label} negatif olamaz (0 veya daha büyük olmalıdır).")
    return num


class LoginRequestSchema(BaseModel):
    """Validation schema for POST /api/auth/login payload."""

    model_config = ConfigDict(extra="forbid")

    username: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=1, max_length=256)

    @field_validator("username", mode="before")
    @classmethod
    def check_username(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("username alanı boş bırakılamaz.")
        return v.strip()

    @field_validator("password", mode="before")
    @classmethod
    def check_password(cls, v: Any) -> str:
        if not isinstance(v, str) or not v:
            raise ValueError("password alanı boş bırakılamaz.")
        return v


class LogFeaturesSchema(BaseModel):
    """Strict validation schema for the 8 required behavioral log features."""

    model_config = ConfigDict(extra="forbid")

    failed_login_attempts: Any = Field(...)
    packet_size_bytes: Any = Field(...)
    connection_duration_sec: Any = Field(...)
    unusual_port_access: Any = Field(...)
    data_transfer_kbps: Any = Field(...)
    request_frequency_per_min: Any = Field(...)
    unique_dst_ports: Any = Field(...)
    off_hours_activity: Any = Field(...)

    @field_validator("failed_login_attempts")
    @classmethod
    def check_failed_logins(cls, v: Any) -> int:
        return _validate_non_negative_int(v, "failed_login_attempts")

    @field_validator("unique_dst_ports")
    @classmethod
    def check_unique_ports(cls, v: Any) -> int:
        return _validate_non_negative_int(v, "unique_dst_ports")

    @field_validator("unusual_port_access")
    @classmethod
    def check_unusual_port(cls, v: Any) -> int:
        return _validate_binary_flag(v, "unusual_port_access")

    @field_validator("off_hours_activity")
    @classmethod
    def check_off_hours(cls, v: Any) -> int:
        return _validate_binary_flag(v, "off_hours_activity")

    @field_validator("packet_size_bytes")
    @classmethod
    def check_packet_size(cls, v: Any) -> float:
        return _validate_non_negative_number(v, "packet_size_bytes")

    @field_validator("connection_duration_sec")
    @classmethod
    def check_duration(cls, v: Any) -> float:
        return _validate_non_negative_number(v, "connection_duration_sec")

    @field_validator("data_transfer_kbps")
    @classmethod
    def check_transfer_rate(cls, v: Any) -> float:
        return _validate_non_negative_number(v, "data_transfer_kbps")

    @field_validator("request_frequency_per_min")
    @classmethod
    def check_request_freq(cls, v: Any) -> float:
        return _validate_non_negative_number(v, "request_frequency_per_min")


class PredictRequestSchema(BaseModel):
    """Validation schema for POST /api/predict request payload."""

    model_config = ConfigDict(extra="forbid")

    source_ip: Optional[str] = "0.0.0.0"
    destination_ip: Optional[str] = "0.0.0.0"
    explanation_method: Any = "shap"
    features: LogFeaturesSchema

    @field_validator("source_ip", "destination_ip", mode="before")
    @classmethod
    def check_ip_address(cls, v: Any, info: Any) -> str:
        field_name = info.field_name
        if not isinstance(v, str):
            raise ValueError(f"{field_name} geçerli bir metin formatında IPv4/IPv6 adresi olmalıdır.")
        cleaned = v.strip()
        if not cleaned:
            raise ValueError(f"{field_name} boş bırakılamaz; geçerli bir IPv4 veya IPv6 adresi giriniz.")
        try:
            parsed = ipaddress.ip_address(cleaned)
        except ValueError as exc:
            raise ValueError(f"{field_name} geçerli bir IPv4 veya IPv6 adresi olmalıdır.") from exc
        return str(parsed)

    @field_validator("explanation_method", mode="before")
    @classmethod
    def check_method(cls, v: Any) -> Literal["shap", "lime"]:
        if not isinstance(v, str):
            raise ValueError("explanation_method yalnızca 'shap' veya 'lime' olmalıdır.")
        normalized = v.strip().lower()
        if normalized not in ALLOWED_METHODS:
            raise ValueError("explanation_method yalnızca 'shap' veya 'lime' olmalıdır.")
        return normalized  # type: ignore[return-value]


def format_pydantic_errors(exc: ValidationError) -> dict[str, str]:
    """Convert Pydantic ValidationError into clean field-keyed Turkish error messages."""
    details: dict[str, str] = {}
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ())) or "body"
        err_type = err.get("type", "")
        msg = err.get("msg", "Geçersiz değer.")

        if err_type == "missing":
            details[loc] = f"{loc} alanı zorunludur ve eksik bırakılamaz."
        elif err_type == "extra_forbidden":
            details[loc] = f"{loc} desteklenmeyen bir alandır."
        elif err_type in {"model_type", "dict_type"}:
            details[loc] = f"{loc} geçerli bir JSON nesnesi olmalıdır."
        else:
            # Strip Pydantic's "Value error, " prefix if present
            cleaned = msg.removeprefix("Value error, ").strip()
            details[loc] = cleaned
    return details


def validate_logs_query_params(args: Any) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
    """Validate GET /api/logs query parameters and return (cleaned_params, errors)."""
    errors: dict[str, str] = {}

    raw_page = args.get("page")
    if raw_page is None or raw_page == "":
        page = 1
    else:
        try:
            page = int(raw_page)
            if page < 1:
                errors["page"] = "page parametresi 1 veya daha büyük bir tam sayı olmalıdır."
        except (TypeError, ValueError):
            errors["page"] = "page parametresi geçerli bir tam sayı olmalıdır."
            page = 1

    raw_per_page = args.get("per_page")
    if raw_per_page is None or raw_per_page == "":
        per_page = 20
    else:
        try:
            per_page = int(raw_per_page)
            if per_page < 1 or per_page > 100:
                errors["per_page"] = "per_page parametresi 1 ile 100 arasında bir tam sayı olmalıdır."
        except (TypeError, ValueError):
            errors["per_page"] = "per_page parametresi geçerli bir tam sayı olmalıdır."
            per_page = 20

    raw_prediction = args.get("prediction")
    prediction: str | None = None
    if raw_prediction is not None and raw_prediction != "":
        normalized_pred = str(raw_prediction).strip().lower()
        if normalized_pred not in ALLOWED_PREDICTIONS:
            errors["prediction"] = "prediction parametresi yalnızca 'threat' veya 'benign' olabilir."
        else:
            prediction = normalized_pred

    raw_risk = args.get("risk_level")
    risk_level: str | None = None
    if raw_risk is not None and raw_risk != "":
        normalized_risk = str(raw_risk).strip().lower()
        if normalized_risk not in ALLOWED_RISK_LEVELS:
            errors["risk_level"] = (
                "risk_level parametresi yalnızca 'low', 'medium', 'high' veya 'critical' olabilir."
            )
        else:
            risk_level = normalized_risk

    if errors:
        return None, errors

    return {
        "page": page,
        "per_page": per_page,
        "prediction": prediction,
        "risk_level": risk_level,
    }, None
