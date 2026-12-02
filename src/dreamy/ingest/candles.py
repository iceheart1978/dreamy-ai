"""Validate and store OHLCV candles. Prices are Decimal (never float)."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

TIMEFRAMES = {"1m", "5m", "15m", "1h", "4h", "1d"}

UPSERT_SQL = (
    "INSERT INTO candles (instrument_id, tf, ts, open, high, low, close, volume) "
    "VALUES ({p},{p},{p},{p},{p},{p},{p},{p}) "
    "ON CONFLICT (instrument_id, tf, ts) DO NOTHING"
)


class CandleError(ValueError):
    pass


@dataclass(frozen=True)
class Candle:
    instrument_id: int
    tf: str
    ts: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal

    def __post_init__(self) -> None:
        if self.tf not in TIMEFRAMES:
            raise CandleError(f"unknown timeframe {self.tf!r}")
        if self.ts.tzinfo is None:
            raise CandleError("timestamp must be timezone-aware")
        if self.ts > datetime.now(timezone.utc):
            raise CandleError(f"timestamp in the future: {self.ts}")
        nums = (self.open, self.high, self.low, self.close, self.volume)
        if not all(n.is_finite() for n in nums):
            raise CandleError("non-finite value")
        if self.low <= 0 or self.volume < 0:
            raise CandleError("low must be > 0 and volume >= 0")
        if self.high < max(self.open, self.close) or self.low > min(self.open, self.close):
            raise CandleError(f"inconsistent OHLC at {self.ts}")


def load_csv(path: str | Path, instrument_id: int, tf: str) -> list[Candle]:
    """CSV columns: ts (ISO-8601 with offset),open,high,low,close,volume.
    Returns candles sorted by ts; duplicate timestamps raise."""
    out: dict[datetime, Candle] = {}
    with open(path, newline="") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            try:
                ts = datetime.fromisoformat(row["ts"])
                if ts.tzinfo:  # naive timestamps are rejected by Candle
                    ts = ts.astimezone(timezone.utc)
                c = Candle(instrument_id, tf, ts,
                           *(Decimal(row[k]) for k in ("open", "high", "low", "close", "volume")))
            except (KeyError, ValueError, InvalidOperation) as e:
                raise CandleError(f"{path}:{line}: {e}") from e
            if c.ts in out:
                raise CandleError(f"{path}:{line}: duplicate ts {c.ts}")
            out[c.ts] = c
    return [out[k] for k in sorted(out)]


def store(conn, candles: list[Candle], placeholder: str = "%s") -> int:
    """Idempotent insert via any DB-API connection. Returns rows attempted."""
    sql = UPSERT_SQL.format(p=placeholder)
    rows = [(c.instrument_id, c.tf, c.ts, c.open, c.high, c.low, c.close, c.volume) for c in candles]
    with conn:
        conn.cursor().executemany(sql, rows)
    return len(rows)
