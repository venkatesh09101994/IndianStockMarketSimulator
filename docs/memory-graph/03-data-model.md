# 03 — Data model

## Units & time

| Concept | Storage |
|---|---|
| Money | integer **paise** (`BigInteger`) |
| Prices | integer **paise** |
| Quantities | integer shares |
| Timestamps | UTC `DateTime` (naive UTC in SQLite) |
| Trading day | `YYYY-MM-DD` **IST** string on positions/snapshots |
| Percentages | float (`day_change_pct`, `return_*_pct`) |

## Tables

| Table | Model | Purpose |
|---|---|---|
| `users` | `User` | Account identity (email unique, bcrypt hash). |
| `accounts` | `Account` | 1:1 with user: `cash_balance`, `starting_balance`, `realized_pnl_total`. |
| `stocks` | `Stock` | Symbol, `yf_symbol`, sector, company metadata, active flag. |
| `latest_quotes` | `LatestQuote` | 1:1 with stock: LTP, prev close, OHLC, volume, 52W, returns. |
| `price_history` | `PriceHistory` | Candles, `interval` = `1d` or `1m`, unique `(stock, interval, ts)`. |
| `orders` | `Order` | Order lifecycle + prices, validity, expiry, blocked funds, placed-price snapshot. |
| `trades` | `Trade` | Immutable fill: price, value, charges, realized P&L, reason. |
| `holdings` | `Holding` | CNC delivery: unique `(user, stock)`, qty + avg buy price. |
| `positions` | `Position` | MIS per day: unique `(user, stock, trade_date)`, net qty (can be short), margin, realized P&L. |
| `wallet_transactions` | `WalletTransaction` | Append-only cash ledger with `balance_after`. |
| `portfolio_snapshots` | `PortfolioSnapshot` | Daily equity: unique `(user, date)`. |
| `watchlist_items` | `WatchlistItem` | Unique `(user, stock)`. |
| `ai_decisions` | `AIDecision` | Analysis/debate/execution/outcome scoring. |
| `app_state` | `AppState` | Key/value flags: replay mode, LLM + AI config. |
| `market_holidays` | `MarketHoliday` | NSE holiday dates (`YYYY-MM-DD`). |

## Relationships

```text
User 1─1 Account
User 1─* Order 1─1 Trade
User 1─* Holding *─1 Stock
User 1─* Position *─1 Stock
User 1─* WalletTransaction
User 1─* PortfolioSnapshot
User 1─* WatchlistItem *─1 Stock
User 1─* AIDecision
Stock 1─1 LatestQuote
Stock 1─* PriceHistory
Stock 1─* Order / Trade / Holding / Position / WatchlistItem
```

All user-owned tables cascade on user delete. `orders`/`trades`/`holdings`/`positions`
also cascade on stock delete; quotes and candles cascade with the stock.

## Invariants

- **One trade per order**: unique index `uix_trades_order_id` on `trades.order_id`.
- **Ledger is append-only**: never update/delete `wallet_transactions` or `trades`.
  Corrections are new rows.
- **History rows are append-only**: trades capture the fill at execution time.
- `orders.blocked_amount` is released on cancel/expiry/reject.
- `positions.net_quantity` positive = long, negative = short; `is_open` gates live P&L.
- `holdings.avg_buy_price` is a weighted average in paise.
- `accounts.starting_balance` is the baseline for overall return; reset updates it.
- `latest_quotes.updated_at` is UTC and drives the "Updated … ago" badge.

## Derived metrics

`history_service.recompute_quote_metrics` fills from daily candles:

- `week52_high`, `week52_low`
- `return_1m_pct`, `return_6m_pct`, `return_1y_pct`
- `avg_volume_20d`

No synthetic values: missing history leaves fields empty/zero rather than invented.

## Migrations

`backend/app/db_migrate.py` is additive-only (SQLite):

- adds columns that older DBs lack (`orders.expires_at`, `charges`, AI fields, …);
- creates the `trades(order_id)` unique index when possible.

New tables are created by `Base.metadata.create_all()`; for destructive changes you
must write an explicit migration or document a manual step.

## DB location

| Context | Path |
|---|---|
| Dev | `./stock_sim.db` (resolved to repo root) |
| Frozen EXE | `data/stock_sim.db` beside the executable |
| Tests | whatever `DATABASE_URL` points at (use a temp file) |

SQLite pragmas: `foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`,
`synchronous=NORMAL`.

## Adding a table

1. Create `backend/app/models/<entity>.py` with `Base` and relationships.
2. Import it in `backend/app/models/__init__.py` so metadata registers.
3. Add Pydantic schemas in `backend/app/schemas/`.
4. If it changes an existing table, add an entry to `db_migrate.py`.
5. Regenerate the memory graph.
