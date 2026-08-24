"""
analyzer.py — Corner-by-corner lap diff logic for Ghost Driver.

Compares driver telemetry against a reference lap and identifies
the key zones where time is lost: braking points, minimum speed,
throttle application, and top speed.
"""

import pandas as pd
import numpy as np


# Distance window (meters) used to define a "corner zone"
CORNER_WINDOW_M = 100


def interpolate_to_common_grid(
    driver: pd.DataFrame, reference: pd.DataFrame, step_m: int = 10
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Interpolate both laps onto a shared distance grid for apples-to-apples comparison.
    """
    max_dist = min(driver.index.max(), reference.index.max())
    grid = np.arange(0, max_dist + step_m, step_m)

    def interp(df: pd.DataFrame) -> pd.DataFrame:
        numeric_cols = df.select_dtypes(include="number").columns
        result = {}
        for col in numeric_cols:
            result[col] = np.interp(grid, df.index.values, df[col].values)
        return pd.DataFrame(result, index=grid)

    return interp(driver), interp(reference)


def find_braking_zones(df: pd.DataFrame, brake_threshold: float = 30.0) -> list[dict]:
    """
    Identify braking zones: contiguous regions where brake_pct > threshold.
    Returns a list of dicts with entry distance, peak brake, and min speed.
    """
    in_zone = False
    zones = []
    zone_start = 0
    zone_speeds = []
    zone_brakes = []

    for dist, row in df.iterrows():
        if row["brake_pct"] >= brake_threshold:
            if not in_zone:
                in_zone = True
                zone_start = dist
                zone_speeds = []
                zone_brakes = []
            zone_speeds.append(row["speed_kmh"])
            zone_brakes.append(row["brake_pct"])
        else:
            if in_zone:
                in_zone = False
                zones.append({
                    "entry_m": zone_start,
                    "exit_m": dist,
                    "min_speed_kmh": round(min(zone_speeds), 1),
                    "peak_brake_pct": round(max(zone_brakes), 1),
                })

    return zones


def compute_lap_diff(driver: pd.DataFrame, reference: pd.DataFrame) -> dict:
    """
    Main analysis function. Returns a structured diff dict covering:
    - Overall lap time delta
    - Speed delta across the lap
    - Throttle application delta
    - Braking zone comparison
    - Corner zones with the biggest time losses
    """
    d, r = interpolate_to_common_grid(driver, reference)

    speed_delta = d["speed_kmh"] - r["speed_kmh"]          # negative = driver is slower
    throttle_delta = d["throttle_pct"] - r["throttle_pct"]  # negative = driver lifts earlier

    driver_lap_time = float(driver["time_s"].max())
    ref_lap_time = float(reference["time_s"].max())
    lap_time_delta_s = round(driver_lap_time - ref_lap_time, 3)

    # Find the 3 worst speed deficit zones (rolling 50m window)
    rolling_deficit = speed_delta.rolling(5, center=True).mean()
    worst_indices = rolling_deficit.nsmallest(3).index.tolist()

    worst_zones = []
    for dist in worst_indices:
        worst_zones.append({
            "distance_m": int(dist),
            "speed_deficit_kmh": round(float(speed_delta.loc[dist]), 1),
            "throttle_delta_pct": round(float(throttle_delta.loc[dist]), 1),
            "driver_speed_kmh": round(float(d.loc[dist, "speed_kmh"]), 1),
            "ref_speed_kmh": round(float(r.loc[dist, "speed_kmh"]), 1),
            "driver_throttle_pct": round(float(d.loc[dist, "throttle_pct"]), 1),
            "ref_throttle_pct": round(float(r.loc[dist, "throttle_pct"]), 1),
            "driver_brake_pct": round(float(d.loc[dist, "brake_pct"]), 1),
            "ref_brake_pct": round(float(r.loc[dist, "brake_pct"]), 1),
        })

    driver_braking_zones = find_braking_zones(d)
    ref_braking_zones = find_braking_zones(r)

    # Overall averages
    avg_speed_delta = round(float(speed_delta.mean()), 1)
    avg_throttle_delta = round(float(throttle_delta.mean()), 1)

    return {
        "driver_lap_time_s": driver_lap_time,
        "reference_lap_time_s": ref_lap_time,
        "lap_time_delta_s": lap_time_delta_s,
        "avg_speed_delta_kmh": avg_speed_delta,
        "avg_throttle_delta_pct": avg_throttle_delta,
        "worst_zones": worst_zones,
        "driver_braking_zones": driver_braking_zones,
        "reference_braking_zones": ref_braking_zones,
        "driver_max_speed_kmh": round(float(d["speed_kmh"].max()), 1),
        "reference_max_speed_kmh": round(float(r["speed_kmh"].max()), 1),
    }
