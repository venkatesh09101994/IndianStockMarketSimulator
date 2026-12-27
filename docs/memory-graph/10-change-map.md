# 10 — Change map

"I want to change X → edit Y."

## Backend

| Task | Primary files | Notes |
|---|---|---|
| Wallet/cash logic | `services/execution_service.py`, `portfolio_service.py` | paise; ledger append-only |
| Order validation | `services/order_service.py` | qty, price, funds, hours, MIS cutoff |
| Fill logic | `services/execution_service.py` | single transaction; one trade/order |
| Limit/SL fills | `services/order_engine.py` | last price vs limit/trigger |
| Order expiry | `order_service.expire_pending_orders`, `main.py` catch-up | release `blocked_amount` |
| MIS square-off | `services/square_off.py`, `jobs/scheduler.py` | 15:15 IST |
| Charges | `services/charges.py`, `frontend/src/utils/charges.ts` | keep both in sync |
| P&L / summary | `services/portfolio_service.py` | day vs total, realized/unrealized |
| Daily snapshots | `services/snapshot_service.py` | unique user+date |
| Market hours/holidays | `services/market_clock.py`, `models/holiday.py` | IST |
| Candles/backfill | `services/history_service.py` | no synthetic data |
| Quote refresh | `jobs/scheduler.py::job_refresh_quotes` | day high/low per IST day |
| Stock onboarding | `services/stock_onboard.py`, `api/stocks.py` | yfinance search |
| Insights/movers | `services/insights_service.py` | reads quotes |
| Backtest strategies | `services/backtest.py`, `api/backtest.py` | SMA/RSI |
| Account reset | `api/admin.py` | custom amount, resets baseline |
| Replay mode | `api/admin.py`, `services/market_clock.py`, `providers/replay_provider.py` | app_state flag |

## AI

| Task | Primary files | Notes |
|---|---|---|
| Prompt/context | `services/ai_trader.py` | quote, history, memory, graph |
| LLM settings | `services/ai_config.py`, `api/ai.py` | DB overrides, key masked |
| Auto-trader guardrails | `services/ai_auto_trader.py` | confidence, caps, dry-run |
| Debate | `services/multi_agent.py` | bull/bear/judge |
| Accuracy | `api/ai.py` (`/evaluate`, `/accuracy`), `models/ai_decision.py` | outcome P&L |
| Stock graph | `services/stock_graph.py`, `api/graph.py` | `data/stock_graph.json` |
| External memory | `services/agentmemory.py` | optional, best-effort |

## API

| Task | Primary files |
|---|---|
| Add/change an endpoint | `api/<domain>.py`, maybe `api/__init__.py` |
| Request/response shape | `schemas/<domain>.py` |
| Auth/user resolution | `api/deps.py`, `services/auth_service.py` |
| CORS/security headers | `main.py`, `config.py` |
| SPA serving | `main.py::get_frontend_dist` / fallback |

## Data

| Task | Primary files |
|---|---|
| Add a column | model file + `db_migrate.py` |
| Add a table | `models/<entity>.py`, `models/__init__.py`, `db_migrate.py` (if needed) |
| Seed stocks/holidays | `seed/seeder.py`, `seed/nifty50.csv` |
| DB location/pragmas | `db.py` |

## Frontend

| Task | Primary files |
|---|---|
| Add a page | `pages/New.tsx`, `App.tsx`, `components/layout/Sidebar.tsx` |
| Dashboard cards | `pages/Dashboard.tsx` |
| Stock table/search | `pages/StocksScreener.tsx` |
| Stock detail/chart | `pages/StockDetail.tsx`, `components/charts/StockAreaChart.tsx` |
| Order ticket | `pages/TradePage.tsx`, `components/trading/OrderModal.tsx` |
| Sell flow | `components/trading/SellConfirmationModal.tsx` |
| Portfolio view | `pages/Portfolio.tsx` |
| Order book | `pages/Orders.tsx` |
| Settings/reset/AI config | `pages/Settings.tsx` |
| AI trader screen | `pages/AITrader.tsx` |
| Knowledge graph screen | `pages/KnowledgeGraph.tsx` |
| Backtest screen | `pages/Backtest.tsx` |
| Global auth state | `store/useAuthStore.ts` |
| Notifications | `store/useNotificationStore.ts` |
| HTTP client/auth retry | `api/client.ts` |
| Date formatting | `utils/datetime.ts` |

## Ops / build

| Task | Primary files |
|---|---|
| Dev servers | `08-ops.md` |
| Desktop launcher | `run.py` |
| EXE packaging | `build_exe.py`, `StockMarketSimulator.spec` |
| Release | `08-ops.md` → Release checklist |
| Memory graph | `scripts/build_memory_graph.py`, `docs/memory-graph/` |

## Tests

| Task | File |
|---|---|
| End-to-end flow | `backend/tests/test_simulation.py` |
| History/expiry | `backend/tests/test_history_and_expiry.py` |
| New backend behaviour | add `backend/tests/test_<area>.py` |

> After structural changes: `python scripts/build_memory_graph.py`
