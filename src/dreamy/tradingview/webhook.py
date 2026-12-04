"""Parse and authenticate TradingView webhook alerts.

TradingView cannot sign requests, so the shared secret travels in the JSON body.
Defences: constant-time secret check, body size cap, freshness window (anti-replay),
strict field validation. Dedup by (symbol, tf, ts, strategy) is the caller's job.
"""
from __future__ import annotations

import hmac
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

MAX_BODY = 4096
MAX_AGE = timedelta(minutes=5)
MAX_SKEW = timedelta(minutes=1)
SIDES = {"buy", "sell", "flat"}
TF_MAP = {"1": "1m", "5": "5m", "15": "15m", "60": "1h", "240": "4h", "D": "1d", "1D": "1d"}
SYMBOL_RE = re.compile(r"^[A-Z0-9_.!-]{1,20}:[A-Z0-9_.!-]{1,30}$")


class AlertError(ValueError):
    pass


@dataclass(frozen=True)
class Alert:
    venue: str
    symbol: str
    tf: str
    side: str
    score: Decimal
    ts: datetime
    strategy: str


def parse_alert(body: bytes, secret: str, now: datetime | None = None) -> Alert:
    if not secret:
        raise AlertError("server secret not configured")  # fail closed
    if len(body) > MAX_BODY:
        raise AlertError("body too large")
    try:
        d = json.loads(body, parse_float=Decimal, parse_int=Decimal)
    except (ValueError, UnicodeDecodeError) as e:
        raise AlertError("invalid JSON") from e
    if not isinstance(d, dict):
        raise AlertError("payload must be an object")
    if not hmac.compare_digest(str(d.get("secret", "")).encode(), secret.encode()):
        raise AlertError("bad secret")

    try:
        ticker, tf, side = str(d["symbol"]).upper(), TF_MAP.get(str(d["tf"])), str(d["side"])
        score, strategy = d["score"], str(d["strategy"])
        ts = datetime.fromisoformat(str(d["ts"]))
    except (KeyError, ValueError) as e:
        raise AlertError(f"bad field: {e}") from e

    if not SYMBOL_RE.match(ticker):
        raise AlertError("symbol must look like VENUE:SYMBOL")
    if tf is None:
        raise AlertError("unsupported timeframe")
    if side not in SIDES:
        raise AlertError("side must be buy/sell/flat")
    if not isinstance(score, Decimal) or not score.is_finite() or not -1 <= score <= 1:
        raise AlertError("score must be a number in [-1, 1]")
    if not re.fullmatch(r"[a-z0-9_]{1,40}", strategy):
        raise AlertError("bad strategy name")
    if ts.tzinfo is None:
        raise AlertError("ts must include timezone")

    now = now or datetime.now(timezone.utc)
    ts = ts.astimezone(timezone.utc)
    if ts > now + MAX_SKEW or ts < now - MAX_AGE:
        raise AlertError("stale or future alert")

    venue, symbol = ticker.split(":", 1)
    return Alert(venue, symbol, tf, side, score, ts, strategy)
