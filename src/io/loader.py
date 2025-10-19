from __future__ import annotations

from typing import Optional

import pandas as pd


def load_ohlcv_csv(path: str) -> pd.DataFrame:
    """
    Load daily OHLCV CSV with columns: date, open, high, low, close, volume.

    Returns a DataFrame indexed by datetime `date`, sorted ascending.
    """
    df = pd.read_csv(path, parse_dates=["date"])  # type: ignore[arg-type]
    expected = ["date", "open", "high", "low", "close", "volume"]
    missing = [c for c in expected if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    df = df.sort_values("date").set_index("date")
    return df[["open", "high", "low", "close", "volume"]]


