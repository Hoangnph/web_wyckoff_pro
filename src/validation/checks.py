from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd


def validate_ohlcv(df: pd.DataFrame) -> Tuple[bool, list[str]]:
    """
    Validate OHLCV invariants and schema.

    Checks:
    - Required columns exist
    - Index is DatetimeIndex, strictly increasing, unique
    - low <= min(open, close) <= max(open, close) <= high
    - volume >= 0
    """
    errors: list[str] = []
    required = ["open", "high", "low", "close", "volume"]
    for c in required:
        if c not in df.columns:
            errors.append(f"Missing column: {c}")

    if not isinstance(df.index, pd.DatetimeIndex):
        errors.append("Index must be DatetimeIndex")
    else:
        if not df.index.is_monotonic_increasing:
            errors.append("Index must be increasing")
        if not df.index.is_unique:
            errors.append("Index must be unique")

    if not df.empty:
        # Allow small floating tolerance
        ref = df["close"].replace(0, np.nan).abs().fillna(1.0)
        eps = (1e-6 + 1e-3 * ref)  # allow ~0.1% relative tolerance
        high_bound = df[["open", "close", "low"]].max(axis=1) - eps
        low_bound = df[["open", "close", "high"]].min(axis=1) + eps
        high_ok = df["high"] >= high_bound
        low_ok = df["low"] <= low_bound
        if not high_ok.all():
            errors.append("Some rows violate high >= max(open, close, low)")
        if not low_ok.all():
            errors.append("Some rows violate low <= min(open, close, high)")
        if (df["volume"] < 0).any():
            errors.append("Negative volume detected")

    return (len(errors) == 0, errors)


def sanitize_ohlcv(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
    """
    Fix minor OHLC inconsistencies by expanding high/low to contain open/close.
    Returns cleaned DataFrame and number of rows adjusted.
    """
    out = df.copy()
    ref = out["close"].replace(0, np.nan).abs().fillna(1.0)
    eps = (1e-6 + 1e-3 * ref)
    max_ocl = out[["open", "close", "low"]].max(axis=1)
    min_och = out[["open", "close", "high"]].min(axis=1)
    need_high = out["high"] + eps < max_ocl
    need_low = out["low"] - eps > min_och
    adjustments = int((need_high | need_low).sum())
    out.loc[need_high, "high"] = max_ocl[need_high]
    out.loc[need_low, "low"] = min_och[need_low]
    return out, adjustments


