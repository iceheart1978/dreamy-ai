import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from dreamy.tradingview import AlertError, parse_alert

NOW = datetime(2024, 6, 1, 12, 0, tzinfo=timezone.utc)
SECRET = "s3cret"


def body(**kw):
    d = {"secret": SECRET, "symbol": "BINANCE:BTCUSDT", "tf": "60", "side": "buy",
         "score": 0.5, "ts": "2024-06-01T11:59:00Z", "strategy": "ema_cross", **kw}
    return json.dumps(d).encode()


def test_valid_alert():
    a = parse_alert(body(), SECRET, NOW)
    assert (a.venue, a.symbol, a.tf, a.side, a.score) == ("BINANCE", "BTCUSDT", "1h", "buy", Decimal("0.5"))


@pytest.mark.parametrize("kw", [
    {"secret": "wrong"}, {"secret": None}, {"symbol": "BTCUSDT"}, {"symbol": "A:B;DROP"},
    {"tf": "7"}, {"side": "long"}, {"score": 2}, {"score": "0.5"}, {"strategy": "Bad Name"},
    {"ts": "2024-06-01T11:59:00"},                     # naive
    {"ts": "2024-06-01T11:00:00Z"},                    # stale (replay)
    {"ts": "2024-06-01T12:05:00Z"},                    # future
])
def test_rejected(kw):
    with pytest.raises(AlertError):
        parse_alert(body(**kw), SECRET, NOW)


@pytest.mark.parametrize("raw", [b"not json", b"[]", b"{" + b" " * 5000 + b"}", body(score=float("nan"))])
def test_rejected_raw(raw):
    with pytest.raises(AlertError):
        parse_alert(raw, SECRET, NOW)


def test_missing_server_secret_fails_closed():
    with pytest.raises(AlertError, match="not configured"):
        parse_alert(body(secret=""), "", NOW)


def test_api_endpoint(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from dreamy.api import app as mod

    monkeypatch.setenv("TV_WEBHOOK_SECRET", SECRET)
    c = TestClient(mod.app)
    ts = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    assert c.post("/webhooks/tradingview", content=body(ts=ts)).json() == {"status": "accepted"}
    assert c.post("/webhooks/tradingview", content=body(ts=ts)).json() == {"status": "duplicate"}
    assert c.post("/webhooks/tradingview", content=body(ts=ts, secret="x")).status_code == 400
