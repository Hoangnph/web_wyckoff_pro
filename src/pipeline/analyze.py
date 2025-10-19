from __future__ import annotations

from dataclasses import asdict
from typing import Dict, Any

import pandas as pd

from src.io.loader import load_ohlcv_csv
from src.validation.checks import validate_ohlcv, sanitize_ohlcv
from src.features.feature_engineering import add_basic_features
from src.tr.tr_detection import detect_tr_candidate
from src.events.wyckoff_events import score_events
from src.filters.regime_filters import add_regime_flags


def analyze_file(path: str, symbol: str) -> dict[str, Any]:
    """Run the full Wyckoff analysis pipeline on a CSV file."""
    df = load_ohlcv_csv(path)
    ok, errs = validate_ohlcv(df)
    if not ok:
        # Attempt sanitization for minor inconsistencies
        df, adjusted = sanitize_ohlcv(df)
        ok2, errs2 = validate_ohlcv(df)
        if not ok2:
            raise ValueError(f"Validation errors after sanitization: {errs2}; adjusted_rows={adjusted}")

    df = add_basic_features(df)
    tr = detect_tr_candidate(df)
    result: dict[str, Any] = {
        "symbol": symbol,
        "rows": len(df),
    }
    if tr is not None:
        df = score_events(df, tr_low=tr.low, tr_high=tr.high)
        df = add_regime_flags(df)
        last = df.iloc[-1]
        result.update({
            "tr_low": tr.low,
            "tr_high": tr.high,
            "tr_confidence": tr.confidence,
            "last_event_score": float(last.get("event_score", 0.0)),
            "risk_on": bool(last.get("risk_on", False)),
            "high_volatility": bool(last.get("high_volatility", False)),
        })
    else:
        df = add_regime_flags(df)
        result.update({
            "tr_low": None,
            "tr_high": None,
            "tr_confidence": 0.0,
            "last_event_score": 0.0,
            "risk_on": bool(df.iloc[-1].get("risk_on", False)),
            "high_volatility": bool(df.iloc[-1].get("high_volatility", False)),
        })

    result["dataframe"] = df
    return result


