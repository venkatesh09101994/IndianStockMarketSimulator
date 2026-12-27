# 01 — System

## One paragraph

A **single-process, local-first paper-trading simulator** for NSE stocks. FastAPI serves
`/api/*` and the built React SPA from the same process. SQLite stores users, stocks,
quotes, candles, orders, trades, holdings, positions, ledger and portfolio snapshots.
APScheduler runs inside the process to refresh quotes, fill resting orders, square off
intraday positions, snapshot equity, expire orders, refresh history and run the AI
trader. Market data comes only through `backend/app/providers/` (yfinance, or a replay
provider for demo mode). The desktop build wraps the server in a pywebview window.

## Runtime flow

```text
run.py (frozen EXE)                    dev: uvicorn app.main:app
  └─ starts uvicorn thread             └─ FastAPI lifespan
       └─ pywebview window  ──HTTP──▶  ┌──────────────────────────────┐
                                       │ FastAPI  /api/*  + SPA files │
                                       │  routers → services → ORM    │
                                       │  APScheduler jobs (in-proc)  │
                                       └──────────────┬───────────────┘
                                                      │
                          ┌───────────────────────────┼───────────────────────────┐
                          ▼                           ▼                           ▼
                    SQLite (WAL)              providers/ (yfinance)        LLM endpoint
              stock_sim.db / data/*.db        quotes, candles, info      OpenAI-compatible
```

Browser flow: React (axios, base `/api`) → FastAPI → services → SQLite.
The frontend never talks to Yahoo Finance or the LLM directly.

## Layers

| Layer | Location | Responsibility |
|---|---|---|
| Entrypoints | `run.py`, `backend/app/main.py`, `frontend/src/main.tsx` | Boot server/UI |
| API | `backend/app/api/` | HTTP validation, auth, schemas, status codes |
| Services | `backend/app/services/` | Business rules: orders, P&L, history, AI |
| Data | `backend/app/models/`, `db.py`, `db_migrate.py` | Tables, session, pragmas, migrations |
| Providers | `backend/app/providers/` | The only market-data integration |
| Jobs | `backend/app/jobs/scheduler.py` | Periodic background work |
| UI | `frontend/src/` | Pages, layout, state, charts |
| Ops | `build_exe.py`, `StockMarketSimulator.spec`, `scripts/` | Build and tooling |

## Key facts

| Fact | Value |
|---|---|
| Default capital | ₹10,00,000 (`STARTING_CASH_PAISE=100000000`) |
| Reset default | ₹1,00,000 (custom amount allowed) |
| Money unit | integer paise everywhere in backend/DB |
| Market hours | 09:15–15:30 IST, Mon–Fri + holiday table |
| MIS square-off | 15:15 IST; new MIS blocked after 15:15 |
| DAY order expiry | next 15:30 IST close; GTT ≈ 1 year |
| Leverage | MIS 5× (20% margin); CNC 1× |
| DB | SQLite with WAL + `busy_timeout=5000` |
| Auth | optional (`ALLOW_ANONYMOUS=true` by default) |
| Quotes | real delayed Yahoo data; no synthetic candles |

## Directory map

```text
backend/app/
  main.py          app + lifespan (seed, migrate, refresh, catch-up)
  config.py        env Settings
  db.py            engine/session/pragmas
  api/             one router per domain
  services/        business logic (orders, portfolio, history, AI)
  models/          SQLAlchemy tables
  schemas/         Pydantic I/O models
  providers/       yfinance + replay
  jobs/scheduler.py
  seed/            nifty50.csv + seeder
frontend/src/
  App.tsx          routes
  pages/           one file per screen
  components/      layout, trading, charts, common
  store/           zustand (auth, notifications)
  api/client.ts    axios instance
  utils/           charges, datetime
scripts/           build_memory_graph.py
docs/memory-graph/ this knowledge base
```

## Startup sequence (`main.py` lifespan)

1. `Base.metadata.create_all()` — create missing tables.
2. `run_migrations()` — additive SQLite column/index migrations.
3. `seed_database()` — idempotent stocks, holidays, demo user.
4. `job_refresh_quotes()` — fresh quotes so the UI never opens stale.
5. `start_scheduler()` — register background jobs.
6. Catch-up: close stale MIS positions, expire missed DAY/GTT orders.
7. Warn if auth is required but `JWT_SECRET` is still the built-in default.

Shutdown stops the scheduler.

## Trust boundaries

- Frontend input is untrusted; every order is re-validated server-side.
- yfinance output is normalized to integer paise in the provider.
- LLM output is advisory; guardrails decide whether a trade may execute.
- The optional `agentmemory` service is best-effort and never required.

## Related

- Backend details → `02-backend.md`
- Data model → `03-data-model.md`
- Runtime rules → `06-runtime-rules.md`
- Ops → `08-ops.md`
