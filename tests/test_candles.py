import sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from dreamy.ingest import Candle, CandleError, load_csv, store

UTC = timezone.utc
T0 = datetime(2024, 1, 1, tzinfo=UTC)


def c(**kw):
    base = dict(instrument_id=1, tf="1d", ts=T0, open=D("10"), high=D("12"),
                low=D("9"), close=D("11"), volume=D("100"))
    return Candle(**{**base, **kw})


def test_valid_candle():
    assert c().close == D("11")


@pytest.mark.parametrize("kw", [
    {"high": D("10.5")},                      # high < close
    {"low": D("10.5")},                       # low > open
    {"low": D("0"), "open": D("1"), "close": D("1")},
    {"volume": D("-1")},
    {"close": D("NaN")},
    {"tf": "2d"},
    {"ts": datetime(2024, 1, 1)},             # naive
    {"ts": datetime.now(UTC) + timedelta(days=1)},
])
def test_invalid_candles_rejected(kw):
    with pytest.raises(CandleError):
        c(**kw)


def write(tmp_path, body):
    p = tmp_path / "x.csv"
    p.write_text("ts,open,high,low,close,volume\n" + body)
    return p


def test_load_csv_sorts_and_converts_to_utc(tmp_path):
    p = write(tmp_path, "2024-01-02T03:00:00+03:00,1,2,1,2,5\n2024-01-01T00:00:00+00:00,1,2,1,1,5\n")
    out = load_csv(p, 1, "1d")
    assert [x.ts for x in out] == [T0, datetime(2024, 1, 2, tzinfo=UTC)]


def test_load_csv_rejects_duplicates_and_bad_rows(tmp_path):
    with pytest.raises(CandleError, match="duplicate"):
        load_csv(write(tmp_path, "2024-01-01T00:00:00Z,1,2,1,1,5\n" * 2), 1, "1d")
    with pytest.raises(CandleError, match=":2:"):
        load_csv(write(tmp_path, "2024-01-01T00:00:00Z,abc,2,1,1,5\n"), 1, "1d")


def test_store_is_idempotent():
    sqlite3.register_adapter(D, str)
    sqlite3.register_adapter(datetime, datetime.isoformat)
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE candles (instrument_id, tf, ts, open, high, low, close, volume,"
                 " PRIMARY KEY (instrument_id, tf, ts))")
    store(conn, [c()], placeholder="?")
    store(conn, [c(), c(ts=T0 + timedelta(days=1))], placeholder="?")
    assert conn.execute("SELECT count(*) FROM candles").fetchone()[0] == 2
