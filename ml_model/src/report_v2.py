"""Read-only evaluation of an inactive V2 artifact against its PostgreSQL test split."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn import metrics
from sqlalchemy import text

from .db_pipeline import _resolve_engine, fetch_splits_from_db
from .explain import ThreatExplainer
from .preprocess import DEFAULT_DATASET_PATH, FEATURE_COLUMNS, preprocess_features
from .train import DEFAULT_MODEL_PATH, DEFAULT_METADATA_PATH

COUNTS = """SELECT split_type, attack_type, is_threat, count(*) AS n
FROM network_logs WHERE dataset_version = 'v2'
GROUP BY split_type, attack_type, is_threat ORDER BY split_type, attack_type"""


def evaluate(model, x, y):
    pred = model.predict(x)
    scores = model.predict_proba(x)[:, 1]
    result = {name: round(float(fn(y, pred)), 4) for name, fn in [
        ("accuracy", metrics.accuracy_score), ("precision", metrics.precision_score),
        ("recall", metrics.recall_score), ("f1_score", metrics.f1_score)]}
    result["roc_auc"] = round(float(metrics.roc_auc_score(y, scores)), 4)
    result["confusion_matrix"] = metrics.confusion_matrix(y, pred).tolist()
    return result


def examples(explainer, x, y):
    scores = explainer.model.predict_proba(x)[:, 1]
    cases = {"Normal": np.argmin(scores), "Şüpheli": np.argmax(scores),
             "Sınır": np.argmin(abs(scores - 0.5))}
    results = {}
    for name, i in cases.items():
        features = x.iloc[i].to_dict()
        shap = explainer.explain_with_shap(features)
        lime = explainer.explain_with_lime(features)
        vector, base = explainer._extract_threat_shap_vector(x.iloc[[i]])
        error = abs(base + vector.sum() - scores[i])
        assert error < 1e-7
        for method in (shap, lime):
            parts = method["feature_contributions"]
            assert len(parts) == 8 and abs(sum(v["impact_percent"] for v in parts) - 100) < .1
        results[name] = dict(features=features, label=int(y.iloc[i]), score=float(scores[i]),
                             base=base, error=float(error), shap=shap["feature_contributions"],
                             lime=lime["feature_contributions"])
    return results


def charts(out, counts, comparison, cases):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), layout="constrained")
    counts.pivot(index="attack_type", columns="split_type", values="n")[["train", "test"]].rename(
        columns={"train": "Eğitim", "test": "Test"},
        index={"benign": "Normal", "brute_force": "Brute force",
               "data_exfiltration": "Veri sızdırma", "recon_or_flood": "Recon/flood"}
    ).plot.barh(stacked=True, color=["#175780", "#28a999"], ax=axes[0])
    axes[0].set(ylabel="", xlabel="Kayıt sayısı", title="Sentetik V2 dağılımı")
    for ax, (name, result) in zip(axes[1:], comparison.items()):
        display = metrics.ConfusionMatrixDisplay(np.array(result["confusion_matrix"]),
                                                 display_labels=["Normal", "Tehdit"])
        display.plot(ax=ax, colorbar=False, cmap="Blues", values_format="d",
                     im_kw={"vmin": 0, "vmax": 650})
        ax.set(title=name + " • ortak V2 testi", xlabel="Tahmin", ylabel="Gerçek sınıf")
    fig.savefig(out / "karsilastirma.png", dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True, layout="constrained")
    for ax, (name, case) in zip(axes, cases.items()):
        values = {v["label"]: v["shap_value"] for v in case["shap"]}
        ax.barh(list(values), list(values.values()),
                color=["#cb503c" if v > 0 else "#147776" for v in values.values()])
        ax.axvline(0, color="#333333", linewidth=.8)
        ax.set(xlim=(-.4, .4), title=f"{name} • skor {case['score']:.3f}", xlabel="SHAP katkısı")
    fig.suptitle("V2 test örnekleri • tehdit skorunu azaltan ve artıran etkiler")
    fig.savefig(out / "shap.png", dpi=180)
    plt.close(fig)


def report(candidate, out):
    engine = _resolve_engine(os.environ["DATABASE_URL"])
    meta = json.loads((candidate / "model_metadata_v2.json").read_text())
    path = candidate / "threat_model_v2.joblib"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == meta["sha256"]
    with engine.connect() as conn:
        counts = pd.read_sql(text(COUNTS), conn)
        row = conn.execute(text("SELECT * FROM model_runs WHERE id=:id"),
                           {"id": meta["model_run_id"]}).mappings().one()
    assert not row["is_active"] and row["artifact_path"] == meta["artifact_path"]
    assert row["dataset_version"] == "v2" and row["model_name"] == "random_forest"
    train, test, stats = fetch_splits_from_db(engine)
    assert len(train) == row["train_size"] == 4000 and len(test) == row["test_size"] == 1000
    assert counts.n.sum() == 5000 and stats["cross_split_duplicate_features"] == 0
    x, y = preprocess_features(test)
    v2 = ThreatExplainer.from_artifact(path)
    # Legacy CSV is used only to check for overlap after fitting. Never used for V2 training.
    old_x, old_y = preprocess_features(pd.read_csv(DEFAULT_DATASET_PATH))
    assert x.merge(old_x, on=FEATURE_COLUMNS).empty
    v1 = joblib.load(DEFAULT_MODEL_PATH)["model"]
    comparison = {"V1": evaluate(v1, x, y), "V2": evaluate(v2.model, x, y)}
    for k, value in meta["metrics"].items():
        assert row[{"precision": "precision_score", "recall": "recall_score"}.get(k, k)] == value
        if k in comparison["V2"]:
            assert value == comparison["V2"][k]
    cases = examples(v2, x, y)
    data = pd.concat([train, test])
    overlap = {}
    for name, frame in [("V1", old_x.assign(is_threat=old_y)), ("V2", data)]:
        overlap[name] = {str(label): {"off_hours": int(group.off_hours_activity.sum()),
                                      "transfer_ge_2000": int((group.data_transfer_kbps >= 2000).sum()),
                                      "ports_ge_9": int((group.unique_dst_ports >= 9).sum()),
                                      "failed_ge_5": int((group.failed_login_attempts >= 5).sum())}
                         for label, group in frame.groupby("is_threat")}
    results = dict(run=meta, counts=counts.to_dict("records"), counts_sql=COUNTS,
                   comparison=comparison, v1_original=json.loads(DEFAULT_METADATA_PATH.read_text())["metrics"],
                   overlap=overlap, cases=cases, v1_csv_test_matches=0)
    out.mkdir(exist_ok=True, parents=True)
    (out / "sonuclar.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    charts(out, counts, comparison, cases)
    print(counts.to_string(index=False), comparison, overlap)
    for key, case in cases.items():
        print(key, case["score"], case["error"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    report(args.candidate, args.out)
