"""Check the served Swagger contract against Flask, including protected endpoints."""
import re


def test_documented_methods_match_routes(app, client):
    spec = client.get("/apispec_1.json").get_json()
    routes = {(re.sub(r"<int:(\w+)>", r"{\1}", rule.rule), method.lower())
              for rule in app.url_map.iter_rules() if rule.rule.startswith("/api/")
              for method in rule.methods - {"HEAD", "OPTIONS"}}
    assert routes == {(path, method) for path, operations in spec["paths"].items()
                      for method in operations}
    assert len(routes) == 10


def test_swagger_protected_operations(client):
    spec = client.get("/apispec_1.json").get_json()
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            if path not in ("/api/auth/login", "/api/health"):
                assert "401" in op["responses"]
                if method == "post":
                    assert {"CsrfTokenAuth": []} in op["security"]
                    assert "403" in op["responses"]
            for response in op["responses"].values():
                ref = response["schema"]["$ref"]
                assert ref.split("/")[-1] in spec["definitions"]


def test_metrics_and_sample_contract(client):
    spec = client.get("/apispec_1.json").get_json()
    defs = spec["definitions"]
    assert {"source_log_id", "model_run_id"} <= defs["ThreatEventResponse"]["properties"].keys()
    assert {"active_version", "comparison", "distribution", "confusion_matrix",
            "training_duration_ms", "sql_fetch_ms"} <= defs["ModelMetrics"]["properties"].keys()
    assert set(defs["SampleAnalysis"]["properties"]) == {"explanation_method"}
    assert not defs["SampleAnalysis"]["additionalProperties"]
    assert "is_threat" not in defs["LogFeaturesInput"]["properties"]
