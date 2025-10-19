from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class EventScores:
    sc_bc: float
    ar: float
    st: float
    spring_ut: float
    sos_sow: float


def score_events(df: pd.DataFrame, tr_low: float, tr_high: float) -> pd.DataFrame:
    """
    Score Wyckoff-like events per bar using simple rule-based heuristics.
    Adds columns: sc_bc, ar, st, spring_ut, sos_sow, event_score
    """
    out = df.copy()
    rng = max(tr_high - tr_low, 1e-9)
    pos_in_tr = (out["close"] - tr_low) / rng
    spread_rel = out.get("spread_rel", (out["high"] - out["low"]) / out["close"].replace(0, np.nan))
    vol_z = out.get("vol_z50", (out["volume"] - out["volume"].rolling(50, min_periods=10).mean()) / out["volume"].rolling(50, min_periods=10).std())

    sc_bc = (
        (vol_z >= 2).astype(float)
        + (spread_rel >= spread_rel.rolling(100, min_periods=30).quantile(0.8)).astype(float)
        + ((out["close"] <= out["low"] + 0.15 * (out["high"] - out["low"])) | (out["close"] >= out["high"] - 0.15 * (out["high"] - out["low"]))).astype(float)
    ) / 3.0

    st = (
        ((out["low"] <= tr_low * 1.002) | (out["high"] >= tr_high * 0.998)).astype(float)
        * (out["body"] <= out["spread"].rolling(20, min_periods=5).median()).astype(float)
        * (out["volume"] <= out["vol_ma20"].fillna(out["volume"]).astype(float)).astype(float)
    )

    spring_ut = (
        (((out["low"] < tr_low) & (out["close"] > tr_low)) | ((out["high"] > tr_high) & (out["close"] < tr_high))).astype(float)
        * (out["volume"] <= out["vol_ma20"].fillna(out["volume"]))
    )

    sos_sow = (
        (((out["close"] > tr_high) & (out["close"] >= out["high"] - 0.2 * out["spread"])) | ((out["close"] < tr_low) & (out["close"] <= out["low"] + 0.2 * out["spread"]))).astype(float)
        * (out["volume"] >= out["vol_ma20"].fillna(out["volume"]))
    )

    # AR is difficult bar-by-bar; use a crude proxy: strong reversal after sc_bc day
    ar = sc_bc.shift(1).fillna(0) * ((out["close"] - out["open"]).abs() >= out["body"].rolling(20, min_periods=5).median())

    out["sc_bc"] = sc_bc.clip(0, 1)
    out["ar"] = ar.astype(float).clip(0, 1)
    out["st"] = st.clip(0, 1)
    out["spring_ut"] = spring_ut.clip(0, 1)
    out["sos_sow"] = sos_sow.clip(0, 1)
    out["event_score"] = (
        1.5 * out["spring_ut"] + 1.2 * out["sos_sow"] + out["st"] + 0.8 * out["sc_bc"] + 0.6 * out["ar"]
    )
    return out


