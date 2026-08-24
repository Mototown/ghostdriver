"""
parser.py — Telemetry CSV ingestion and normalization for Ghost Driver.

Expected CSV columns:
    lap, distance_m, speed_kmh, throttle_pct, brake_pct, gear, steering_deg, time_s

The 'lap' column distinguishes 'driver' rows from 'reference' rows.
"""

import pandas as pd
from pathlib import Path


REQUIRED_COLUMNS = {
    "lap", "distance_m", "speed_kmh", "throttle_pct", "brake_pct", "gear", "time_s"
}


def load_telemetry(filepath: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load a telemetry CSV and split into driver and reference DataFrames.

    Returns:
        (driver_df, reference_df) — both indexed by distance_m
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Telemetry file not found: {filepath}")

    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Telemetry CSV is missing required columns: {missing}")

    df["distance_m"] = pd.to_numeric(df["distance_m"], errors="coerce")
    df["speed_kmh"] = pd.to_numeric(df["speed_kmh"], errors="coerce")
    df["throttle_pct"] = pd.to_numeric(df["throttle_pct"], errors="coerce")
    df["brake_pct"] = pd.to_numeric(df["brake_pct"], errors="coerce")
    df["gear"] = pd.to_numeric(df["gear"], errors="coerce")
    df["time_s"] = pd.to_numeric(df["time_s"], errors="coerce")

    driver_df = df[df["lap"].str.strip().str.lower() == "driver"].copy()
    reference_df = df[df["lap"].str.strip().str.lower() == "reference"].copy()

    if driver_df.empty:
        raise ValueError("No 'driver' rows found in telemetry CSV.")
    if reference_df.empty:
        raise ValueError("No 'reference' rows found in telemetry CSV.")

    driver_df = driver_df.set_index("distance_m").sort_index()
    reference_df = reference_df.set_index("distance_m").sort_index()

    return driver_df, reference_df


def lap_summary(df: pd.DataFrame, label: str) -> dict:
    """Return a high-level summary dict for a lap DataFrame."""
    return {
        "label": label,
        "total_distance_m": float(df.index.max()),
        "lap_time_s": float(df["time_s"].max()),
        "avg_speed_kmh": round(float(df["speed_kmh"].mean()), 1),
        "max_speed_kmh": round(float(df["speed_kmh"].max()), 1),
        "avg_throttle_pct": round(float(df["throttle_pct"].mean()), 1),
        "avg_brake_pct": round(float(df["brake_pct"].mean()), 1),
    }
