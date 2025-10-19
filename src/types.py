from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypedDict


class OhlcvRow(TypedDict):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


Phase = Literal["accumulation", "distribution", "markup", "markdown", "neutral"]


@dataclass(frozen=True)
class TradingRange:
    start: str
    end: str | None
    low: float
    high: float
    confidence: float


