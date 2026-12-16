"""Flasgger OpenAPI / Swagger UI template and configuration for CyberTrace."""

SWAGGER_CONFIG = {
    "headers": [],
    "specs": [
        {
            "endpoint": "apispec_1",
            "route": "/apispec_1.json",
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/",
    # Prevents Flasgger 0.9.7.1 swagger.html from rendering Python `None` into JS
    "auth": "{}",
}

SWAGGER_TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "CyberTrace XAI Threat Detection API",
        "description": (
            "Siber tehdit ve davranış analizi için makine öğrenmesi tahminleri, "
            "SHAP/LIME açıklanabilirlik yüzdeleri ve PostgreSQL log kaydı sunan REST API.\n\n"
            "**Kimlik Doğrulama Kullanımı:** Önce `POST /api/auth/login` ile giriş yapın "
            "(tarayıcı oturum çerezini otomatik saklar), ardından yanıttaki `csrf_token` değerini "
            "sağ üstteki **Authorize (`X-CSRF-Token`)** alanına girerek durum değiştiren istekleri test edin."
        ),
        "version": "2.3.0",
    },
    "basePath": "/",
    "schemes": ["http", "https"],
    "securityDefinitions": {
        "CsrfTokenAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-CSRF-Token",
            "description": "POST /api/auth/login yanıtından alınan csrf_token değeri.",
        }
    },
    "tags": [
        {"name": "Model", "description": "PostgreSQL test örnekleri ve model ölçümleri"},
        {"name": "Auth", "description": "Oturum açma, kapatma ve aktif kullanıcı doğrulaması"},
        {"name": "System", "description": "Sistem ve veritabanı sağlık kontrolleri"},
        {"name": "Prediction", "description": "Tekil ağ/oturum logu tehdit analizi ve XAI"},
        {"name": "Logs", "description": "PostgreSQL üzerinde saklanan geçmiş analiz kayıtları"},
    ],
    "definitions": {
        "LoginRequest": {
            "type": "object",
            "required": ["username", "password"],
            "additionalProperties": False,
            "properties": {
                "username": {"type": "string", "example": "demo_user"},
                "password": {"type": "string", "format": "password", "example": "<yerel-parolanız>"},
            },
        },
        "AuthResponse": {
            "type": "object",
            "properties": {
                "authenticated": {"type": "boolean", "example": True},
                "username": {"type": "string", "example": "demo_user"},
                "csrf_token": {"type": "string", "example": "random-csrf-token"},
            },
        },
        "LogFeaturesInput": {
            "type": "object",
            "required": [
                "failed_login_attempts",
                "packet_size_bytes",
                "connection_duration_sec",
                "unusual_port_access",
                "data_transfer_kbps",
                "request_frequency_per_min",
                "unique_dst_ports",
                "off_hours_activity",
            ],
            "additionalProperties": False,
            "properties": {
                "failed_login_attempts": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Negatif olmayan tam sayı",
                    "example": 18,
                },
                "packet_size_bytes": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Ortalama paket boyutu (Byte, >= 0)",
                    "example": 340.0,
                },
                "connection_duration_sec": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Bağlantı süresi (sn, >= 0)",
                    "example": 3.5,
                },
                "unusual_port_access": {
                    "type": "integer",
                    "enum": [0, 1],
                    "description": "Sıra dışı port erişimi (yalnızca 0 veya 1)",
                    "example": 1,
                },
                "data_transfer_kbps": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Veri transfer hızı (kbps, >= 0)",
                    "example": 210.0,
                },
                "request_frequency_per_min": {
                    "type": "number",
                    "minimum": 0,
                    "description": "İstek sıklığı (istek/dk, >= 0)",
                    "example": 145.0,
                },
                "unique_dst_ports": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Benzersiz hedef port sayısı (negatif olmayan tam sayı)",
                    "example": 2,
                },
                "off_hours_activity": {
                    "type": "integer",
                    "enum": [0, 1],
                    "description": "Mesai dışı aktivite (yalnızca 0 veya 1)",
                    "example": 1,
                },
            },
        },
        "PredictRequest": {
            "type": "object",
            "required": ["features"],
            "additionalProperties": False,
            "properties": {
                "source_ip": {
                    "type": "string",
                    "description": "Geçerli IPv4 veya IPv6 adresi",
                    "example": "185.220.101.42",
                },
                "destination_ip": {
                    "type": "string",
                    "description": "Geçerli IPv4 veya IPv6 adresi",
                    "example": "10.0.15.20",
                },
                "explanation_method": {
                    "type": "string",
                    "enum": ["shap", "lime"],
                    "default": "shap",
                    "example": "shap",
                },
                "features": {"$ref": "#/definitions/LogFeaturesInput"},
            },
        },
        "FeatureContribution": {
            "type": "object",
            "properties": {
                "feature": {"type": "string", "example": "request_frequency_per_min"},
                "label": {"type": "string", "example": "İstek Sıklığı (istek/dk)"},
                "value": {"type": "number", "example": 145.0},
                "shap_value": {"type": "number", "example": 0.267532},
                "lime_weight": {"type": "number", "example": 0.406739},
                "impact_percent": {"type": "number", "example": 42.04},
                "direction": {
                    "type": "string",
                    "enum": ["increases_threat", "decreases_threat", "neutral"],
                    "example": "increases_threat",
                },
            },
        },
        "ThreatEventResponse": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "example": 1},
                "source_ip": {"type": "string", "example": "185.220.101.42"},
                "destination_ip": {"type": "string", "example": "10.0.15.20"},
                "prediction": {"type": "string", "enum": ["threat", "benign"], "example": "threat"},
                "is_threat": {"type": "boolean", "example": True},
                "threat_probability": {"type": "number", "example": 0.9758},
                "threat_probability_percent": {"type": "number", "example": 97.58},
                "risk_level": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "critical"],
                    "example": "critical",
                },
                "model_type": {"type": "string", "example": "random_forest"},
                "explanation_method": {"type": "string", "example": "shap"},
                "base_value": {"type": "number", "example": 0.500261},
                "input_features": {"$ref": "#/definitions/LogFeaturesInput"},
                "feature_contributions": {
                    "type": "array",
                    "items": {"$ref": "#/definitions/FeatureContribution"},
                },
                "created_at": {"type": "string", "format": "date-time"},
            },
        },
        "LogsListResponse": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {"$ref": "#/definitions/ThreatEventResponse"},
                },
                "total": {"type": "integer", "example": 1},
                "page": {"type": "integer", "example": 1},
                "per_page": {"type": "integer", "example": 20},
                "pages": {"type": "integer", "example": 1},
                "summary": {
                    "type": "object",
                    "properties": {
                        "total_events": {"type": "integer", "example": 1},
                        "threat_count": {"type": "integer", "example": 1},
                        "benign_count": {"type": "integer", "example": 0},
                        "critical_count": {"type": "integer", "example": 1},
                    },
                },
            },
        },
        "HealthResponse": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["ok", "degraded"], "example": "ok"},
                "database": {"type": "string", "enum": ["ok", "unavailable"], "example": "ok"},
                "ml_model_ready": {"type": "boolean", "example": True},
            },
        },
        "ErrorResponse": {
            "type": "object",
            "properties": {
                "error": {"type": "string", "example": "Doğrulama hatası: Gönderilen veriler geçersiz."},
                "details": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                },
            },
        },
    },
}

# Shared response schemas. Session cookies are managed by the browser in Swagger 2.0.
defs = SWAGGER_TEMPLATE["definitions"]
score_fields = {
    **{k: {"type": "number", "minimum": 0, "maximum": 1}
       for k in ("accuracy", "precision", "recall", "f1_score", "roc_auc")},
    "confusion_matrix": {
        "type": "array", "minItems": 2, "maxItems": 2,
        "description": "Satırlar gerçek, sütunlar tahmin. Sıra normal ve tehdit.",
        "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "integer"}},
    },
}
defs["ModelScores"] = {"type": "object", "properties": score_fields}
defs["ModelMetrics"] = {
    "type": "object",
    "properties": {
        **score_fields,
        **{k: {"type": "integer"} for k in ("id", "train_size", "test_size")},
        **{k: {"type": "string"} for k in ("model_name", "model_version", "dataset_version",
                                             "dataset_source", "active_version")},
        "trained_at": {"type": "string", "format": "date-time"},
        "sql_fetch_ms": {"type": "number"},
        "training_duration_ms": {"type": "number"},
        "is_active": {"type": "boolean"},
        "distribution": {"type": "object", "properties": {
            "normal": {"type": "integer"}, "threat": {"type": "integer"}}},
        "comparison": {"type": "object", "x-nullable": True, "properties": {
            "v1": {"$ref": "#/definitions/ModelScores"}, "v2": {"$ref": "#/definitions/ModelScores"}}},
    },
}
defs["LogoutResponse"] = {"type": "object", "properties": {
    "authenticated": {"type": "boolean", "example": False}, "message": {"type": "string"}}}
defs["SampleList"] = {"type": "object", "properties": {
    "items": {"type": "array", "maxItems": 30, "items": {"type": "object", "properties": {
        "id": {"type": "integer"}, "features": {"$ref": "#/definitions/LogFeaturesInput"}}}}}}
defs["SampleAnalysis"] = {
    "type": "object", "additionalProperties": False,
    "properties": {"explanation_method": {"type": "string", "enum": ["shap", "lime"], "default": "shap"}},
    "example": {"explanation_method": "lime"},
}
event = defs["ThreatEventResponse"]["properties"]
for column in ("model_run_id", "source_log_id"):
    event[column] = {"type": "integer", "x-nullable": True}
event["base_value"]["x-nullable"] = True
event["model_type"]["x-nullable"] = True
event["threat_probability"]["description"] = "Kalibre edilmemiş model skoru."
