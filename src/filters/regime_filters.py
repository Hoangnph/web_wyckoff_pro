from __future__ import annotations

import pandas as pd


def add_regime_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Add simple regime flags: risk_on if close > sma200 and sma200 slope up."""
    out = df.copy()
    sma200 = out.get("sma200")
    if sma200 is None:
        out["sma200"] = out["close"].rolling(200, min_periods=50).mean()
        sma200 = out["sma200"]
    slope = sma200 - sma200.shift(5)
    out["risk_on"] = (out["close"] > sma200) & (slope > 0)
    out["high_volatility"] = out.get("atrp", (out["high"] - out["low"]) / out["close"]).rolling(14, min_periods=5).mean() > 0.06
    return out


