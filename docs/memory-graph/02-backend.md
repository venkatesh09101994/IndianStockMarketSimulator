# 02 — Backend

## Request lifecycle

```text
HTTP → router (api/*.py)
     → Depends(get_db)              SQLAlchemy session (closed in finally)
     → Depends(get_current_user)    JWT cookie/Bearer; anonymous fallback
     → service function             business rules + transaction
     → Pydantic response_model      paise → rupees at the boundary
```

Routers stay thin. Anything involving money, fills, P&L or market rules belongs in
`services/`.

## API modules (`backend/app/api/`)

| File | Prefix | Responsibility |
|---|---|---|
| `auth.py` | `/auth` | signup, login, logout, me |
| `stocks.py` | — | stock list/detail/history/compare/search/add, market refresh/status/ticker |
| `orders.py` | `/orders` | place, list, cancel |
| `portfolio.py` | `/portfolio` | summary, holdings, positions, trades, allocation, snapshots, wallet, CSV exports, benchmark |
| `watchlist.py` | `/watchlist` | list/add/remove |
| `insights.py` | `/insights` | movers |
| `admin.py` | — | replay start/stop, `POST /account/reset` |
| `ai.py` | `/ai` | analyze, execute, config, test, debate, evaluate, accuracy, status |
| `graph.py` | `/graph` | build, stats, neighbors, full |
| `backtest.py` | `/backtest` | run |
| `deps.py` | — | `get_db`, `get_current_user` |
| `__init__.py` | `/api` | aggregates routers |

Full generated endpoint table: `00-index.generated.md` → *API endpoints*.

Route-order gotcha: static paths must be declared **before** dynamic ones
(e.g. `/stocks/compare` before `/stocks/{symbol}`), otherwise FastAPI shadows them.

## Services (`backend/app/services/`)

### Trading core

| File | Key symbols | Notes |
|---|---|---|
| `execution_service.py` | `execute_order(db, order, fill_price, reason)` | **The only fill path.** Cash, holding/position, trade, ledger in one transaction. |
| `order_service.py` | `place_order`, `cancel_order`, `expire_pending_orders` | Validation, blocked funds, DAY/GTT expiry. |
| `order_engine.py` | `run_order_engine` | Fills resting LIMIT / SL-M orders from stored quotes. |
| `square_off.py` | `square_off_mis_positions`, `close_stale_mis_positions` | 15:15 IST + startup cleanup. |
| `charges.py` | `compute_charges`, `charges_breakdown` | Brokerage/STT/exchange/GST/stamp. |
| `portfolio_service.py` | `get_portfolio_summary`, `get_holdings_list`, `get_positions_list`, `get_sector_allocation` | P&L math; returns rupee schemas. |
| `snapshot_service.py` | `take_daily_snapshots` | Daily equity curve. |

### Market data

| File | Key symbols | Notes |
|---|---|---|
| `market_clock.py` | `get_ist_now`, `is_market_open`, `is_mis_allowed`, `is_replay_mode` | IST + holidays + replay. |
| `history_service.py` | `replace_history`, `upsert_history`, `refresh_daily_history`, `backfill_*`, `recompute_quote_metrics`, `purge_old_minute_candles` | Real candles only; derived 52W/returns. |
| `stock_onboard.py` | `search_online`, `add_stock` | Online symbol discovery. |
| `insights_service.py` | `get_market_insights` | Movers/momentum. |

### AI

| File | Key symbols | Notes |
|---|---|---|
| `ai_trader.py` | `analyze`, `execute_decision` | Single-symbol LLM flow. |
| `ai_auto_trader.py` | `run_auto_trader` | Scheduled watchlist trading + guardrails. |
| `ai_config.py` | `get_llm_config`, `set_llm_config`, `get_ai_config`, `set_ai_config` | DB-backed settings, secret masking. |
| `multi_agent.py` | `debate` | Bull/bear/judge. |
| `agentmemory.py` | `is_available`, `recall`, `remember` | Optional external memory. |
| `backtest.py` | `run_backtest` | SMA crossover / RSI. |
| `stock_graph.py` | `build_graph`, `load_graph`, `neighbors`, `sector_peers` | Sector + correlation graph. |

### Support

`auth_service.py` (bcrypt + JWT), `market_clock.py`, `utils/time.py`.

## Providers (`backend/app/providers/`)

| File | Role |
|---|---|
| `base.py` | `PriceProvider` ABC: `get_quotes`, `get_history`, `get_company_info` |
| `yfinance_provider.py` | yfinance → normalized paise dicts |
| `replay_provider.py` | replays stored candles as live quotes; falls back to yfinance |
| `__init__.py` | `get_active_provider(is_replay)` |

Rule: no yfinance imports outside this package.

## Models & schemas

- `models/` = SQLAlchemy tables (one entity per file; `stock.py` holds `Stock`,
  `LatestQuote`, `PriceHistory`).
- `schemas/` = Pydantic request/response models. **Rupees live here**, not in the DB.
- `db_migrate.py` applies additive `ALTER TABLE` changes for older databases.

Details → `03-data-model.md`.

## Jobs

Registered in `jobs/scheduler.py`. See `06-runtime-rules.md` for the schedule table.

## Adding a feature — checklist

1. Add/extend the SQLAlchemy model + `db_migrate.py` addition if needed.
2. Add Pydantic schemas (rupees at the boundary).
3. Put logic in a service, not the router.
4. Add the router endpoint and include it in `api/__init__.py` if new.
5. Add tests under `backend/tests/`.
6. Regenerate the memory graph.

## Error conventions

- `HTTPException(status_code=..., detail='human readable')`.
- 400 invalid input/insufficient funds; 401 auth; 404 missing resource.
- Services raise `ValueError`/`HTTPException` consumed by routers.
- Background jobs catch and log; they must never kill the scheduler.
