from __future__ import annotations

import numpy as np
import pandas as pd


def add_basic_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add spread, body, true range, volume MAs and z-scores."""
    out = df.copy()
    out["spread"] = out["high"] - out["low"]
    out["body"] = (out["close"] - out["open"]).abs()
    out["tr"] = (out[["high", "close" ]].max(axis=1) - out[["low", "close"]].min(axis=1))
    out["vol_ma20"] = out["volume"].rolling(20, min_periods=5).mean()
    vol_mean50 = out["volume"].rolling(50, min_periods=10).mean()
    vol_std50 = out["volume"].rolling(50, min_periods=10).std()
    out["vol_z50"] = (out["volume"] - vol_mean50) / vol_std50
    out["spread_rel"] = out["spread"] / out["close"].replace(0, np.nan)
    out["atr14"] = out["tr"].rolling(14, min_periods=5).mean()
    out["atrp"] = out["atr14"] / out["close"].replace(0, np.nan)
    out["sma200"] = out["close"].rolling(200, min_periods=50).mean()
    return out


