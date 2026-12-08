"""Leak-free data validation, cleaning, feature generation, and time-based splitting."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

MODEL_VERSION = "medigrid-ml-v2.0"
RANDOM_SEED = 42


@dataclass(frozen=True)
class DataQualityReport:
    total_points: int
    missing_filled: int
    negatives_clamped: int
    zero_demand_ratio: float
    is_cold_start: bool


def validate_and_clean_series(raw_values: list[float | None]) -> tuple[np.ndarray, DataQualityReport]:
    """Validate, impute missing values, and clamp negatives without future leakage."""
    if not raw_values:
        return np.asarray([0.0], dtype=float), DataQualityReport(1, 1, 0, 1.0, True)

    cleaned: list[float] = []
    missing_count = 0
    negative_count = 0
    last_valid = 0.0

    for val in raw_values:
        if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
            missing_count += 1
            cleaned.append(last_valid)
        elif val < 0:
            negative_count += 1
            cleaned.append(0.0)
            last_valid = 0.0
        else:
            fval = float(val)
            cleaned.append(fval)
            last_valid = fval

    arr = np.asarray(cleaned, dtype=float)
    zero_ratio = float(np.mean(arr == 0.0))
    return arr, DataQualityReport(
        total_points=len(arr),
        missing_filled=missing_count,
        negatives_clamped=negative_count,
        zero_demand_ratio=round(zero_ratio, 3),
        is_cold_start=len(arr) < 14,
    )


def build_causal_features(series: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Generate strictly causal lag and rolling-mean features (zero future leakage)."""
    xs: list[list[float]] = []
    ys: list[float] = []
    for idx in range(3, len(series)):
        window = series[idx - 3 : idx]
        xs.append(
            [
                float(series[idx - 1]),
                float(series[idx - 2]),
                float(series[idx - 3]),
                float(np.mean(window)),
                float(idx),
            ]
        )
        ys.append(float(series[idx]))
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


def chronological_split(
    X: np.ndarray, y: np.ndarray, val_size: int = 5
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Split features chronologically so validation strictly follows training."""
    split_idx = max(4, len(X) - val_size)
    return X[:split_idx], X[split_idx:], y[:split_idx], y[split_idx:]
