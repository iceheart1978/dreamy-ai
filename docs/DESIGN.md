# Dreamy AI — System Design (Phase 1)

## 1. Goal
Analyse stocks, crypto and forex, simulate outcomes, propose risk-checked trades. Owner effort ≤ 3 h/day. Paper trading until Phase 14 sign-off.

## 2. Architecture
```
TradingView webhooks ─┐
Market data APIs ─────┼─> ingest ──> TimescaleDB (candles, ticks, macro)
News/macro feeds ─────┘                 │
                                         v
              analysis engines (stocks / crypto / forex, ML models)
                                         v
              Monte Carlo simulator  ──>  decision engine
                                         v
                                   risk manager  ──(approved)──> broker adapter (paper → live)
                                         v
                    FastAPI  ──>  Next.js dashboard   |  Redis = cache + job queue
```
Each box is a Python module under `src/dreamy/<name>/` with one public interface, so it can be tested and reviewed alone.

## 3. Modules
| Module | Input | Output |
|---|---|---|
| `ingest` | provider data, TradingView alerts | rows in `candles`, `signals` |
| `analysis` | candles | features + score per symbol (−1..1) |
| `simulation` | returns history | distribution of P&L, VaR, CVaR, P(loss) |
| `decision` | scores + simulation | `Proposal(symbol, side, size, stop, target, reason)` |
| `risk` | proposal + portfolio | approved / rejected + reason |
| `broker` | approved order | fill (paper by default) |
| `api` / `web` | — | REST + dashboard |

## 4. Data model (TimescaleDB)
- `instruments(id, symbol, asset_class, venue, currency)`
- `candles(instrument_id, ts, tf, open, high, low, close, volume)` — hypertable on `ts`, PK `(instrument_id, tf, ts)`
- `signals(id, ts, instrument_id, source, score, payload jsonb)`
- `proposals(id, ts, instrument_id, side, qty, stop, target, sim_var, status, reason)`
- `orders(id, proposal_id, mode['paper'|'live'], status, fill_price, fee, ts)`
- `positions(instrument_id, qty, avg_price, updated_at)`
- `audit_log(id, ts, actor, action, details jsonb)` — append-only

## 5. Risk policy (defaults, configurable)
- Max risk per trade: 1 % of equity (distance to stop × size).
- Max daily loss: 3 % → trading halts until next day.
- Max drawdown: 10 % → full kill-switch, owner must re-enable.
- Max exposure per asset class: 40 %; per symbol: 10 %.
- Every proposal must have a stop-loss and simulated CVaR(95 %) within limits.
- `LIVE_TRADING_ENABLED=False` unless env flag AND signed approval file are both present.

## 6. Validation rules (enforced in review)
- No look-ahead: features at `t` use data `≤ t−1` bar close.
- Backtests include fees, spread and slippage; walk-forward split, out-of-sample last 20 %.
- Report Sharpe, Sortino, max DD, win rate, profit factor, trade count.

## 7. Security
- Secrets only in `.env` / GitHub Secrets; broker keys trade-only (no withdrawal), IP-whitelisted.
- AI agents never receive API keys.
- Dependencies pinned; CI runs tests + Claude review on every PR.

## 8. Build order
Phase 2 `ingest` + schema → 3 TradingView webhook → 4 `analysis` → 6 `simulation` → 7 `decision` → 8 `risk` → 9 dashboard → 10–12 broker + backtest + paper.
