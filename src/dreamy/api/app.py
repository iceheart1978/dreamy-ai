"""HTTP API. Run: uvicorn dreamy.api.app:app"""
from __future__ import annotations

import logging
import os
from collections import deque

from fastapi import FastAPI, HTTPException, Request

from dreamy.tradingview import AlertError, parse_alert

log = logging.getLogger("dreamy.api")
app = FastAPI(title="Dreamy AI")
_seen: deque[tuple] = deque(maxlen=10_000)  # replay/dup guard; moves to Redis later
ALERTS: deque = deque(maxlen=1_000)          # consumed by analysis engines (Phase 4)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/webhooks/tradingview", status_code=202)
async def tradingview(request: Request):
    body = await request.body()
    try:
        alert = parse_alert(body, os.environ.get("TV_WEBHOOK_SECRET", ""))
    except AlertError as e:
        log.warning("rejected TradingView alert: %s", e)  # never log the body (contains secret)
        raise HTTPException(status_code=400, detail="rejected")
    key = (alert.venue, alert.symbol, alert.tf, alert.ts, alert.strategy)
    if key in _seen:
        return {"status": "duplicate"}
    _seen.append(key)
    ALERTS.append(alert)
    return {"status": "accepted"}
