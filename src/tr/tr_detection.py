from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class TradingRangeCandidate:
    start: pd.Timestamp
    end: Optional[pd.Timestamp]
    low: float
    high: float
    confidence: float


def detect_tr_candidate(df: pd.DataFrame, lookback: int = 150) -> Optional[TradingRangeCandidate]:
    """
    Heuristic TR detection: find a climax by spread*volume, then AR, define band.
    Returns latest candidate or None.
    """
    if len(df) < 60:
        return None
    window = df.tail(lookback)
    metric = (window["high"] - window["low"]) * window["volume"]
    if metric.isna().all():
        return None
    climax_idx = metric.idxmax()
    down_climax = window.loc[climax_idx, "close"] < window.loc[climax_idx, "open"]
    post = window.loc[climax_idx:]
    if down_climax:
        ar_idx = post["close"].idxmax()
    else:
        ar_idx = post["close"].idxmin()
    tr_low = float(min(window.loc[climax_idx, "low"], window.loc[ar_idx, "low"]))
    tr_high = float(max(window.loc[climax_idx, "high"], window.loc[ar_idx, "high"]))

    tests = 0
    recent = window.loc[ar_idx:]
    # Count touches with shrinking volume as crude ST proxy
    below_eps = 0.001 * window["close"].iloc[-1]
    for _, r in recent.iterrows():
        if abs(r["low"] - tr_low) <= below_eps or abs(r["high"] - tr_high) <= below_eps:
            tests += 1

    width = max(tr_high - tr_low, 1e-6)
    confidence = min(1.0, 0.2 + 0.1 * tests + 0.2 * np.tanh(width / (recent["close"].median() * 0.1)))
    return TradingRangeCandidate(start=ar_idx, end=None, low=tr_low, high=tr_high, confidence=float(confidence))


