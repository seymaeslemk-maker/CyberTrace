"""Synthetic cybersecurity log generation and preprocessing for CyberTrace."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_DATASET_PATH = DATA_DIR / "synthetic_cyber_logs.csv"
V2_DATASET_PATH = DATA_DIR / "synthetic_cyber_logs_v2.csv"

TARGET_COLUMN = "is_threat"

FEATURE_SPECS: list[dict[str, Any]] = [
    {
        "name": "failed_login_attempts",
        "label": "Başarısız Giriş Denemeleri",
        "dtype": "int",
        "default": 0,
        "min": 0,
    },
    {
        "name": "packet_size_bytes",
        "label": "Ortalama Paket Boyutu (Byte)",
        "dtype": "float",
        "default": 512.0,
        "min": 0.0,
    },
    {
        "name": "connection_duration_sec",
        "label": "Bağlantı Süresi (sn)",
        "dtype": "float",
        "default": 12.0,
        "min": 0.0,
    },
    {
        "name": "unusual_port_access",
        "label": "Sıra Dışı Port Erişimi",
        "dtype": "int",
        "default": 0,
        "min": 0,
        "max": 1,
    },
    {
        "name": "data_transfer_kbps",
        "label": "Veri Transfer Hızı (kbps)",
        "dtype": "float",
        "default": 120.0,
        "min": 0.0,
    },
    {
        "name": "request_frequency_per_min",
        "label": "İstek Sıklığı (istek/dk)",
        "dtype": "float",
        "default": 15.0,
        "min": 0.0,
    },
    {
        "name": "unique_dst_ports",
        "label": "Benzersiz Hedef Port Sayısı",
        "dtype": "int",
        "default": 2,
        "min": 0,
    },
    {
        "name": "off_hours_activity",
        "label": "Mesai Dışı Aktivite",
        "dtype": "int",
        "default": 0,
        "min": 0,
        "max": 1,
    },
]

FEATURE_COLUMNS: list[str] = [spec["name"] for spec in FEATURE_SPECS]
FEATURE_LABELS: dict[str, str] = {spec["name"]: spec["label"] for spec in FEATURE_SPECS}
FEATURE_DEFAULTS: dict[str, Any] = {spec["name"]: spec["default"] for spec in FEATURE_SPECS}


def _sample_benign_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate realistic normal user/network session logs."""
    return pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=0.3, size=count).clip(0, 4),
            "packet_size_bytes": rng.normal(loc=520, scale=180, size=count).clip(64, 1500),
            "connection_duration_sec": rng.exponential(scale=25.0, size=count).clip(0.2, 300),
            "unusual_port_access": rng.binomial(1, 0.04, size=count),
            "data_transfer_kbps": rng.lognormal(mean=4.6, sigma=0.8, size=count).clip(5, 2500),
            "request_frequency_per_min": rng.normal(loc=18, scale=9, size=count).clip(1, 70),
            "unique_dst_ports": rng.poisson(lam=2.0, size=count).clip(1, 8),
            "off_hours_activity": rng.binomial(1, 0.12, size=count),
            TARGET_COLUMN: np.zeros(count, dtype=int),
            "attack_type": "benign",
        }
    )


def _sample_brute_force_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate brute-force / credential stuffing attack logs."""
    return pd.DataFrame(
        {
            "failed_login_attempts": rng.integers(6, 35, size=count),
            "packet_size_bytes": rng.normal(loc=310, scale=90, size=count).clip(64, 900),
            "connection_duration_sec": rng.exponential(scale=4.0, size=count).clip(0.1, 45),
            "unusual_port_access": rng.binomial(1, 0.25, size=count),
            "data_transfer_kbps": rng.lognormal(mean=4.0, sigma=0.6, size=count).clip(5, 800),
            "request_frequency_per_min": rng.normal(loc=110, scale=35, size=count).clip(35, 350),
            "unique_dst_ports": rng.poisson(lam=1.5, size=count).clip(1, 6),
            "off_hours_activity": rng.binomial(1, 0.65, size=count),
            TARGET_COLUMN: np.ones(count, dtype=int),
            "attack_type": "brute_force",
        }
    )


def _sample_exfiltration_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate data exfiltration / suspicious outbound transfer logs."""
    return pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=1.2, size=count).clip(0, 8),
            "packet_size_bytes": rng.normal(loc=1380, scale=160, size=count).clip(800, 9000),
            "connection_duration_sec": rng.normal(loc=420, scale=160, size=count).clip(60, 1800),
            "unusual_port_access": rng.binomial(1, 0.72, size=count),
            "data_transfer_kbps": rng.normal(loc=9500, scale=3200, size=count).clip(2200, 35000),
            "request_frequency_per_min": rng.normal(loc=32, scale=14, size=count).clip(5, 120),
            "unique_dst_ports": rng.poisson(lam=2.5, size=count).clip(1, 10),
            "off_hours_activity": rng.binomial(1, 0.78, size=count),
            TARGET_COLUMN: np.ones(count, dtype=int),
            "attack_type": "data_exfiltration",
        }
    )


def _sample_port_scan_and_flood_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate port scanning and high-frequency request flood logs."""
    return pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=2.0, size=count).clip(0, 10),
            "packet_size_bytes": rng.normal(loc=140, scale=65, size=count).clip(40, 600),
            "connection_duration_sec": rng.exponential(scale=1.2, size=count).clip(0.02, 15),
            "unusual_port_access": rng.binomial(1, 0.85, size=count),
            "data_transfer_kbps": rng.lognormal(mean=5.8, sigma=1.1, size=count).clip(20, 12000),
            "request_frequency_per_min": rng.normal(loc=260, scale=85, size=count).clip(80, 900),
            "unique_dst_ports": rng.integers(12, 120, size=count),
            "off_hours_activity": rng.binomial(1, 0.55, size=count),
            TARGET_COLUMN: np.ones(count, dtype=int),
            "attack_type": "recon_or_flood",
        }
    )


def generate_synthetic_dataset(
    n_samples: int = 5000,
    threat_ratio: float = 0.35,
    random_state: int = 42,
    save_path: str | Path | None = DEFAULT_DATASET_PATH,
) -> pd.DataFrame:
    """Generate a realistic synthetic network/session log dataset for threat detection."""
    rng = np.random.default_rng(random_state)

    n_threats = int(round(n_samples * threat_ratio))
    n_benign = n_samples - n_threats

    n_brute = n_threats // 3
    n_exfil = n_threats // 3
    n_scan = n_threats - n_brute - n_exfil

    frames = [
        _sample_benign_logs(rng, n_benign),
        _sample_brute_force_logs(rng, n_brute),
        _sample_exfiltration_logs(rng, n_exfil),
        _sample_port_scan_and_flood_logs(rng, n_scan),
    ]

    df = pd.concat(frames, ignore_index=True)

    for col in ("packet_size_bytes", "connection_duration_sec", "data_transfer_kbps", "request_frequency_per_min"):
        df[col] = df[col].round(2)

    df = df.sample(frac=1.0, random_state=random_state).reset_index(drop=True)

    if save_path is not None:
        out_path = Path(save_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_path, index=False)

    return df


def load_dataset(csv_path: str | Path = DEFAULT_DATASET_PATH) -> pd.DataFrame:
    """Load cybersecurity log dataset from CSV, generating it if missing."""
    path = Path(csv_path)
    if not path.exists():
        return generate_synthetic_dataset(save_path=path)
    return pd.read_csv(path)


def prepare_features(
    data: pd.DataFrame | dict[str, Any] | list[dict[str, Any]],
    feature_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Normalize a DataFrame or single/list log dictionary into model-ready features."""
    cols = feature_columns or FEATURE_COLUMNS

    if isinstance(data, dict):
        df = pd.DataFrame([data])
    elif isinstance(data, list):
        df = pd.DataFrame(data)
    elif isinstance(data, pd.DataFrame):
        df = data.copy()
    else:
        raise TypeError(f"Unsupported input type for prepare_features: {type(data)!r}")

    spec_map = {spec["name"]: spec for spec in FEATURE_SPECS}

    for col in cols:
        spec = spec_map.get(col, {"dtype": "float", "default": 0.0})
        default_val = spec["default"]

        if col not in df.columns:
            df[col] = default_val

        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(default_val)

        if "min" in spec:
            df[col] = df[col].clip(lower=spec["min"])
        if "max" in spec:
            df[col] = df[col].clip(upper=spec["max"])

        if spec["dtype"] == "int":
            df[col] = df[col].round().astype(int)
        else:
            df[col] = df[col].astype(float)

    return df[cols]


def preprocess_features(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series | None]:
    """Extract cleaned feature matrix X and optional target series y from a dataset."""
    X = prepare_features(df, FEATURE_COLUMNS)
    y = df[TARGET_COLUMN].astype(int) if TARGET_COLUMN in df.columns else None
    return X, y


def _sample_v2_benign_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate V2 normal traffic including legitimate heavy transfers and off-hours work."""
    n_heavy = int(round(count * 0.14))
    n_off_hours = int(round(count * 0.16))
    n_standard = count - n_heavy - n_off_hours

    standard = pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=0.45, size=n_standard).clip(0, 5),
            "packet_size_bytes": rng.normal(loc=540, scale=210, size=n_standard).clip(64, 1500),
            "connection_duration_sec": rng.exponential(scale=28.0, size=n_standard).clip(0.2, 400),
            "unusual_port_access": rng.binomial(1, 0.06, size=n_standard),
            "data_transfer_kbps": rng.lognormal(mean=4.8, sigma=0.9, size=n_standard).clip(5, 4500),
            "request_frequency_per_min": rng.normal(loc=22, scale=12, size=n_standard).clip(1, 95),
            "unique_dst_ports": rng.poisson(lam=2.4, size=n_standard).clip(1, 12),
            "off_hours_activity": rng.binomial(1, 0.12, size=n_standard),
            TARGET_COLUMN: np.zeros(n_standard, dtype=int),
            "attack_type": "benign",
        }
    )

    # Legitimate large backups, software updates, and media/artifact syncs
    heavy_transfer = pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=0.5, size=n_heavy).clip(0, 5),
            "packet_size_bytes": rng.normal(loc=1260, scale=220, size=n_heavy).clip(600, 1500),
            "connection_duration_sec": rng.normal(loc=280, scale=140, size=n_heavy).clip(30, 1200),
            "unusual_port_access": rng.binomial(1, 0.28, size=n_heavy),
            "data_transfer_kbps": rng.lognormal(mean=7.8, sigma=0.75, size=n_heavy).clip(600, 18000),
            "request_frequency_per_min": rng.normal(loc=38, scale=18, size=n_heavy).clip(5, 130),
            "unique_dst_ports": rng.poisson(lam=3.2, size=n_heavy).clip(1, 12),
            "off_hours_activity": rng.binomial(1, 0.35, size=n_heavy),
            TARGET_COLUMN: np.zeros(n_heavy, dtype=int),
            "attack_type": "benign",
        }
    )

    # Legitimate off-hours remote logins (occasional typos) & API batch bursts
    off_hours_burst = pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=2.2, size=n_off_hours).clip(0, 8),
            "packet_size_bytes": rng.normal(loc=460, scale=180, size=n_off_hours).clip(64, 1450),
            "connection_duration_sec": rng.exponential(scale=45.0, size=n_off_hours).clip(0.5, 500),
            "unusual_port_access": rng.binomial(1, 0.18, size=n_off_hours),
            "data_transfer_kbps": rng.lognormal(mean=5.2, sigma=0.95, size=n_off_hours).clip(10, 6000),
            "request_frequency_per_min": rng.normal(loc=68, scale=28, size=n_off_hours).clip(10, 180),
            "unique_dst_ports": rng.poisson(lam=4.2, size=n_off_hours).clip(1, 16),
            "off_hours_activity": np.ones(n_off_hours, dtype=int),
            TARGET_COLUMN: np.zeros(n_off_hours, dtype=int),
            "attack_type": "benign",
        }
    )

    return pd.concat([standard, heavy_transfer, off_hours_burst], ignore_index=True)


def _sample_v2_brute_force_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate V2 brute-force logs including low-and-slow credential stuffing."""
    return pd.DataFrame(
        {
            "failed_login_attempts": rng.negative_binomial(n=4, p=0.28, size=count).clip(3, 35),
            "packet_size_bytes": rng.normal(loc=340, scale=125, size=count).clip(64, 1200),
            "connection_duration_sec": rng.exponential(scale=7.0, size=count).clip(0.1, 90),
            "unusual_port_access": rng.binomial(1, 0.30, size=count),
            "data_transfer_kbps": rng.lognormal(mean=4.2, sigma=0.8, size=count).clip(5, 2000),
            "request_frequency_per_min": rng.normal(loc=95, scale=42, size=count).clip(18, 320),
            "unique_dst_ports": rng.poisson(lam=2.0, size=count).clip(1, 10),
            "off_hours_activity": rng.binomial(1, 0.62, size=count),
            TARGET_COLUMN: np.ones(count, dtype=int),
            "attack_type": "brute_force",
        }
    )


def _sample_v2_exfiltration_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate V2 data exfiltration logs overlapping with legitimate heavy transfers."""
    return pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=1.6, size=count).clip(0, 9),
            "packet_size_bytes": rng.normal(loc=1280, scale=230, size=count).clip(500, 3500),
            "connection_duration_sec": rng.normal(loc=360, scale=180, size=count).clip(35, 1600),
            "unusual_port_access": rng.binomial(1, 0.68, size=count),
            "data_transfer_kbps": rng.lognormal(mean=8.6, sigma=0.75, size=count).clip(900, 35000),
            "request_frequency_per_min": rng.normal(loc=42, scale=22, size=count).clip(4, 150),
            "unique_dst_ports": rng.poisson(lam=3.0, size=count).clip(1, 12),
            "off_hours_activity": rng.binomial(1, 0.72, size=count),
            TARGET_COLUMN: np.ones(count, dtype=int),
            "attack_type": "data_exfiltration",
        }
    )


def _sample_v2_recon_and_flood_logs(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Generate V2 port scanning & request flood logs including slow stealthy probes."""
    return pd.DataFrame(
        {
            "failed_login_attempts": rng.poisson(lam=2.2, size=count).clip(0, 12),
            "packet_size_bytes": rng.normal(loc=190, scale=110, size=count).clip(40, 900),
            "connection_duration_sec": rng.exponential(scale=2.5, size=count).clip(0.02, 40),
            "unusual_port_access": rng.binomial(1, 0.78, size=count),
            "data_transfer_kbps": rng.lognormal(mean=5.6, sigma=1.15, size=count).clip(15, 14000),
            "request_frequency_per_min": rng.normal(loc=195, scale=90, size=count).clip(35, 750),
            "unique_dst_ports": rng.negative_binomial(n=3, p=0.08, size=count).clip(5, 120),
            "off_hours_activity": rng.binomial(1, 0.55, size=count),
            TARGET_COLUMN: np.ones(count, dtype=int),
            "attack_type": "recon_or_flood",
        }
    )


def generate_v2_synthetic_dataset(
    n_samples: int = 5000,
    threat_ratio: float = 0.35,
    test_size: float = 0.2,
    random_state: int = 42,
    save_path: str | Path | None = None,
) -> pd.DataFrame:
    """Generate V2 realistic synthetic logs with natural class overlap and clean train/test split."""
    rng = np.random.default_rng(random_state)

    # Oversample slightly to allow deduplication on feature vectors without losing exact n_samples
    pool_size = int(n_samples * 1.15)
    n_threats = int(round(pool_size * threat_ratio))
    n_benign = pool_size - n_threats

    n_brute = n_threats // 3
    n_exfil = n_threats // 3
    n_scan = n_threats - n_brute - n_exfil

    df = pd.concat(
        [
            _sample_v2_benign_logs(rng, n_benign),
            _sample_v2_brute_force_logs(rng, n_brute),
            _sample_v2_exfiltration_logs(rng, n_exfil),
            _sample_v2_recon_and_flood_logs(rng, n_scan),
        ],
        ignore_index=True,
    )

    for col in (
        "packet_size_bytes",
        "connection_duration_sec",
        "data_transfer_kbps",
        "request_frequency_per_min",
    ):
        df[col] = df[col].round(2)

    df = df.drop_duplicates(subset=FEATURE_COLUMNS).reset_index(drop=True)

    target_threats = int(round(n_samples * threat_ratio))
    target_benign = n_samples - target_threats

    benign_pool = df[df[TARGET_COLUMN] == 0].sample(
        n=target_benign, random_state=random_state
    )
    threat_pool = df[df[TARGET_COLUMN] == 1].sample(
        n=target_threats, random_state=random_state
    )

    sampled = pd.concat([benign_pool, threat_pool], ignore_index=True)
    sampled = sampled.sample(frac=1.0, random_state=random_state).reset_index(drop=True)

    train_idx, test_idx = train_test_split(
        sampled.index,
        test_size=test_size,
        random_state=random_state,
        stratify=sampled[TARGET_COLUMN],
    )
    sampled["split_type"] = "train"
    sampled.loc[test_idx, "split_type"] = "test"
    sampled["dataset_version"] = "v2"

    if save_path is not None:
        out_path = Path(save_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sampled.to_csv(out_path, index=False)

    return sampled
