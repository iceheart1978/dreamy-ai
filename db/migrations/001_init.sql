CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE instruments (
  id          SERIAL PRIMARY KEY,
  symbol      TEXT NOT NULL,
  asset_class TEXT NOT NULL CHECK (asset_class IN ('stock','crypto','forex')),
  venue       TEXT NOT NULL,
  currency    TEXT NOT NULL,
  UNIQUE (symbol, venue)
);

CREATE TABLE candles (
  instrument_id INT NOT NULL REFERENCES instruments(id),
  tf     TEXT NOT NULL,                -- '1m','1h','1d'
  ts     TIMESTAMPTZ NOT NULL,         -- bar open time, UTC
  open   NUMERIC NOT NULL,
  high   NUMERIC NOT NULL,
  low    NUMERIC NOT NULL,
  close  NUMERIC NOT NULL,
  volume NUMERIC NOT NULL CHECK (volume >= 0),
  CHECK (high >= GREATEST(open, close) AND low <= LEAST(open, close) AND low > 0),
  PRIMARY KEY (instrument_id, tf, ts)
);
SELECT create_hypertable('candles', 'ts');

CREATE TABLE signals (
  id BIGSERIAL, ts TIMESTAMPTZ NOT NULL,
  instrument_id INT NOT NULL REFERENCES instruments(id),
  source TEXT NOT NULL, score NUMERIC NOT NULL CHECK (score BETWEEN -1 AND 1),
  payload JSONB NOT NULL DEFAULT '{}', PRIMARY KEY (id, ts)
);
SELECT create_hypertable('signals', 'ts');

CREATE TABLE audit_log (
  id BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor TEXT NOT NULL, action TEXT NOT NULL, details JSONB NOT NULL DEFAULT '{}'
);
CREATE RULE audit_no_update AS ON UPDATE TO audit_log DO INSTEAD NOTHING;
CREATE RULE audit_no_delete AS ON DELETE TO audit_log DO INSTEAD NOTHING;
