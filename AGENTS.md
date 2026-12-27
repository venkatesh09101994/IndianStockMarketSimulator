# AGENTS.md — AI entrypoint

**Read this first.** This repo ships a compact **project memory graph** so any AI agent
can understand it quickly and cheaply. Do not crawl the whole repository.

## Fast path

1. Read this file (~1 minute).
2. Skim `docs/memory-graph/00-index.generated.md` for generated facts (endpoints,
   tables, routes, jobs, settings).
3. Open **only** the focused doc for your task (table below).
4. Use `docs/memory-graph/graph.json` to jump around: `nodes` are files,
   `edges` are imports, plus generated endpoint/table/route/job indexes.

| I need to… | Read | ~tokens |
|---|---|---|
| Understand the system | `docs/memory-graph/01-system.md` | 900 |
| Change backend logic | `docs/memory-graph/02-backend.md` | 1.2k |
| Touch the database | `docs/memory-graph/03-data-model.md` | 900 |
| Add/change an API | `docs/memory-graph/04-api.md` | 900 |
| Change the UI | `docs/memory-graph/05-frontend.md` | 900 |
| Touch orders, market hours, jobs | `docs/memory-graph/06-runtime-rules.md` | 1.1k |
| Work on AI features | `docs/memory-graph/07-ai.md` | 800 |
| Run, test, build, ship | `docs/memory-graph/08-ops.md` | 800 |
| Avoid breaking invariants | `docs/memory-graph/09-conventions.md` | 900 |
| Find the file for a task | `docs/memory-graph/10-change-map.md` | 800 |
| One-shot overview | `docs/memory-graph/00-index.generated.md` | 2.5k |

If the docs and code disagree, **the code wins** — then update the docs and run the
generator.

## What this project is

A local-first **NSE paper-trading simulator**: real (delayed) Yahoo Finance quotes,
virtual cash, CNC delivery + MIS intraday trading, limit/SL orders, P&L, insights,
an LLM trader with a multi-agent debate, a stock knowledge graph, and strategy
backtests. Backend FastAPI + SQLite; frontend React 19 + Vite + Tailwind.

## Non-negotiables

- **Money and prices are integer paise** (`1 rupee = 100 paise`) in the DB and backend.
  Convert to rupees only at the API/schema/UI boundary.
- **Every fill goes through** `backend/app/services/execution_service.py::execute_order`.
  Market, limit, SL and square-off paths must reuse it inside one DB transaction.
- **Only `providers/` imports yfinance.** The rest of the backend reads stored data.
- **Every user-owned query filters by `user_id`.**
- **The wallet ledger and trades are append-only** (never update/delete history rows).
- **Timestamps are stored UTC**, displayed/evaluated in IST (`Asia/Kolkata`).
- **Never trust the frontend** — re-validate cash, quantity, price and market hours.
- **No synthetic market history** — charts must show real stored candles or an honest
  empty state.
- **One trade per order** is enforced by a unique index on `trades.order_id`.

## Commands (Windows / PowerShell)

```powershell
# Backend dev server
$env:PYTHONPATH='backend'; python -m uvicorn app.main:app --reload --port 8000

# Frontend dev server
npm --prefix frontend run dev

# Backend tests (use a throwaway DB; never the real one)
$env:PYTHONPATH='backend'
$env:DATABASE_URL='sqlite:///C:/Users/Venkatesh/AppData/Local/Temp/opencode/test.db'
python -m pytest backend/tests -q

# Lint / type-check / build
python -m ruff check backend
npm --prefix frontend run lint
npm --prefix frontend run build

# Portable Windows EXE (rebuilds frontend, then PyInstaller)
python build_exe.py
```

## Memory-graph maintenance

The graph is generated from the source, not hand-maintained:

```powershell
python scripts/build_memory_graph.py          # regenerate
python scripts/build_memory_graph.py --check  # fail if stale
```

Run it after adding/removing modules, API endpoints, tables, routes or scheduler jobs.
`00-index.generated.md` and `graph.json` are generated; the numbered docs are curated.

## Definition of done

- Backend: tests pass and `ruff check backend` is clean.
- Frontend: `npm --prefix frontend run lint` and `npm --prefix frontend run build` pass.
- If behaviour changed, update the relevant `docs/memory-graph/*.md` and regenerate the graph.
- If a release build is requested, rebuild `dist/StockMarketSimulator.exe`.

## Where not to waste tokens

- Do not open `frontend/dist`, `build/`, `node_modules`, `*.db`, `*.exe`, or logs.
- Do not read all of `architecture.md`; it is the original blueprint, partly historical.
- Prefer `graph.json` / the generated index over grepping the tree.
