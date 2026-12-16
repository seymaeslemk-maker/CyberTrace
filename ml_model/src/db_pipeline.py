"""PostgreSQL data ingestion, SQL querying, and model_runs persistence for CyberTrace."""

from __future__ import annotations

import json
import time
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .preprocess import FEATURE_COLUMNS, TARGET_COLUMN, generate_v2_synthetic_dataset

SQL_FETCH_SPLIT_QUERY = """
SELECT
    failed_login_attempts,
    packet_size_bytes,
    connection_duration_sec,
    unusual_port_access,
    data_transfer_kbps,
    request_frequency_per_min,
    unique_dst_ports,
    off_hours_activity,
    is_threat
FROM network_logs
WHERE dataset_version = :dataset_version AND split_type = :split_type
ORDER BY id ASC
""".strip()


def _normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def _resolve_engine(engine_or_url: Engine | str) -> Engine:
    if isinstance(engine_or_url, Engine):
        return engine_or_url
    return create_engine(_normalize_pg_url(engine_or_url), future=True)


def seed_network_logs_v2(
    engine_or_url: Engine | str,
    n_samples: int = 5000,
    random_state: int = 42,
) -> dict[str, Any]:
    """Idempotently seed the V2 synthetic dataset into PostgreSQL `network_logs`."""
    engine = _resolve_engine(engine_or_url)

    df = generate_v2_synthetic_dataset(
        n_samples=n_samples,
        random_state=random_state,
        save_path=None,
    )

    records = df[
        FEATURE_COLUMNS + [TARGET_COLUMN, "attack_type", "dataset_version", "split_type"]
    ].to_dict(orient="records")

    insert_sql = text(
        """
        INSERT INTO network_logs (
            failed_login_attempts,
            packet_size_bytes,
            connection_duration_sec,
            unusual_port_access,
            data_transfer_kbps,
            request_frequency_per_min,
            unique_dst_ports,
            off_hours_activity,
            is_threat,
            attack_type,
            dataset_version,
            split_type,
            created_at
        ) VALUES (
            :failed_login_attempts,
            :packet_size_bytes,
            :connection_duration_sec,
            :unusual_port_access,
            :data_transfer_kbps,
            :request_frequency_per_min,
            :unique_dst_ports,
            :off_hours_activity,
            :is_threat,
            :attack_type,
            :dataset_version,
            :split_type,
            NOW()
        )
        """
    )

    with engine.begin() as conn:
        # Serialize imports and compare all values, including the labels and split.
        conn.execute(text("LOCK TABLE network_logs IN SHARE ROW EXCLUSIVE MODE"))
        fields = list(records[0])
        current = conn.execute(text(
            f"SELECT {', '.join(fields)} FROM network_logs WHERE dataset_version = 'v2'"
        )).all()
        expected = {tuple(row.values()): row for row in records}
        present = set(map(tuple, current))
        if len(present) != len(current) or not present.issubset(expected):
            raise ValueError("V2 verisi uyuşmuyor. Hiçbir kayıt silinmedi.")
        missing = [row for key, row in expected.items() if key not in present]
        if missing:
            conn.execute(insert_sql, missing)

    return {"seeded": bool(missing), "existing_count": len(current), "inserted_count": len(missing)}


def validate_split(frame: pd.DataFrame) -> None:
    """Reject invalid SQL data before any filling, clipping or integer conversion."""
    values = frame[FEATURE_COLUMNS + [TARGET_COLUMN]]
    if not np.isfinite(values.to_numpy(dtype=float)).all() or (values < 0).any().any():
        raise ValueError("Eksik, sonsuz veya negatif değer")
    if set(frame[TARGET_COLUMN]) != {0, 1}:
        raise ValueError("Her iki sınıf da gerekli")
    for col in ("unusual_port_access", "off_hours_activity"):
        if not frame[col].isin([0, 1]).all():
            raise ValueError(col)
    for col in ("unique_dst_ports", "failed_login_attempts"):
        if (frame[col] % 1 != 0).any():
            raise ValueError(col)
    if frame.duplicated(FEATURE_COLUMNS).any():
        raise ValueError("Tekrarlanan özellikler")


def fetch_splits_from_db(
    engine_or_url: Engine | str, dataset_version: str = "v2",
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Query `network_logs` via SQL for train and test splits and check for cross-split overlap."""
    engine = _resolve_engine(engine_or_url)

    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        t0 = time.perf_counter()
        train_rows = conn.execute(text(SQL_FETCH_SPLIT_QUERY), {"dataset_version": dataset_version, "split_type": "train"}).mappings().all()
        test_rows = conn.execute(text(SQL_FETCH_SPLIT_QUERY), {"dataset_version": dataset_version, "split_type": "test"}).mappings().all()
        sql_fetch_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    train_df = pd.DataFrame([dict(r) for r in train_rows])
    test_df = pd.DataFrame([dict(r) for r in test_rows])

    if train_df.empty or test_df.empty:
        raise RuntimeError(
            "PostgreSQL `network_logs` tablosunda yeterli train/test verisi bulunamadı."
        )

    validate_split(train_df)
    validate_split(test_df)
    train_tuples = set(
        map(tuple, train_df[FEATURE_COLUMNS].itertuples(index=False, name=None))
    )
    test_tuples = set(
        map(tuple, test_df[FEATURE_COLUMNS].itertuples(index=False, name=None))
    )
    overlap_count = len(train_tuples.intersection(test_tuples))

    if overlap_count:
        raise ValueError("Eğitim ve test özellikleri çakışıyor")

    stats = {
        "sql_fetch_ms": sql_fetch_ms,
        "train_count": int(len(train_df)),
        "test_count": int(len(test_df)),
        "cross_split_duplicate_features": int(overlap_count),
        "sql_query": SQL_FETCH_SPLIT_QUERY,
    }
    return train_df, test_df, stats


def record_model_run_in_db(
    engine_or_url: Engine | str,
    run_payload: dict[str, Any],
    activate: bool = False,
) -> int:
    """Persist a model training & evaluation record into PostgreSQL `model_runs`."""
    engine = _resolve_engine(engine_or_url)

    with engine.begin() as conn:
        if activate:
            conn.execute(text("UPDATE model_runs SET is_active = FALSE WHERE is_active = TRUE"))

        insert_sql = text(
            """
            INSERT INTO model_runs (
                model_name,
                dataset_version,
                dataset_source,
                train_size,
                test_size,
                accuracy,
                precision_score,
                recall_score,
                f1_score,
                roc_auc,
                confusion_matrix,
                sql_fetch_ms,
                training_duration_ms,
                artifact_path,
                is_active,
                trained_at
            ) VALUES (
                :model_name,
                :dataset_version,
                :dataset_source,
                :train_size,
                :test_size,
                :accuracy,
                :precision_score,
                :recall_score,
                :f1_score,
                :roc_auc,
                CAST(:confusion_matrix AS JSONB),
                :sql_fetch_ms,
                :training_duration_ms,
                :artifact_path,
                :is_active,
                NOW()
            )
            RETURNING id
            """
        )

        params = {
            **run_payload,
            "confusion_matrix": json.dumps(run_payload["confusion_matrix"]),
            "is_active": bool(activate),
        }
        run_id = conn.execute(insert_sql, params).scalar_one()

    return int(run_id)
