# 08 — Ops (run, test, build, ship)

## Prerequisites

| Tool | Notes |
|---|---|
| Python 3.11+ | repo has been built with 3.14; a local `venv` may be broken on some machines |
| Node 20+ / npm | frontend |
| `pip install -r requirements.txt` | backend deps |
| `npm install --prefix frontend` | frontend deps |
| PyInstaller | only for the EXE (`pip install pyinstaller`) |

## Development

```powershell
# Terminal 1 — API on :8000
$env:PYTHONPATH='backend'
python -m uvicorn app.main:app --reload --port 8000

# Terminal 2 — Vite on :5173 (proxies /api to :8000)
npm --prefix frontend run dev
```

Open `http://localhost:5173`. API docs: `http://localhost:8000/docs`.

### Desktop-style run

```powershell
python run.py
```

Starts uvicorn and opens a maximized pywebview window.

## Tests

Use a throwaway DB — never the real `stock_sim.db`:

```powershell
$env:PYTHONPATH='backend'
$env:DATABASE_URL='sqlite:///C:/Users/Venkatesh/AppData/Local/Temp/opencode/test.db'
Remove-Item 'C:\Users\Venkatesh\AppData\Local\Temp\opencode\test.db*' -ErrorAction SilentlyContinue
python -m pytest backend/tests -q
```

| File | Covers |
|---|---|
| `test_simulation.py` | signup/login, weak-password rejection, order, portfolio, reset |
| `test_history_and_expiry.py` | candle upsert/derived metrics, DAY/GTT expiry + fund release |
| `test_trading_safety.py` | stale-order claim, LIMIT fill, cancel refund, square-off, SL-M gap reject, backtest dedupe, AI key safety, config sanitising, backtest validation |

`backend/tests/conftest.py` forces a temp DB and `TESTING=1` (skips the startup
network refresh and scheduler), so tests are deterministic and never touch the
real database. A CI workflow (backend lint/tests + frontend lint/build) is kept as a
template at `docs/ci-workflow.yml`; copy it to `.github/workflows/ci.yml` and push with
a token that has the `workflow` scope to enable it. The memory-graph freshness check
is likewise provided as `docs/memory-graph-workflow.yml`.

## Lint / checks

```powershell
python -m ruff check backend
npm --prefix frontend run lint      # oxlint (warnings allowed)
npm --prefix frontend run build     # tsc -b && vite build
```

## Build the portable EXE

```powershell
python build_exe.py
```

1. `npm run build` in `frontend/`.
2. `PyInstaller --clean --noconfirm StockMarketSimulator.spec`.

Output: `dist/StockMarketSimulator.exe` (one file, ~53 MB). Runtime files created next
to the EXE: `data/stock_sim.db`, `startup.log`, optional `.env`.

The spec bundles `backend/`, `frontend/dist/`, `.env`, seed data and the pywebview
runtime. The EXE is intentionally committed for releases; `frontend/dist` is not.

## Release checklist

```powershell
python scripts/build_memory_graph.py --check
python -m pytest backend/tests -q
npm --prefix frontend run build
python build_exe.py
git add -A
git commit -m "…"
git push
```

Then create a **GitHub Release** (a push alone does not update the Releases page) and
attach the EXE. The binary is above GitHub's 50 MB recommendation; the push still works
with a warning.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./stock_sim.db` | DB location |
| `STARTING_CASH_PAISE` | `100000000` | new account capital (₹10L) |
| `MIS_MARGIN_PERCENT` | `20` | MIS margin ⇒ 5× leverage |
| `FLAT_FEE_PAISE` | `0` | flat fee override |
| `PRICE_REFRESH_SECONDS` | `60` | quote job interval |
| `ORDER_ENGINE_SECONDS` | `60` | resting-order interval |
| `MARKET_OPEN` / `MARKET_CLOSE` | `09:15` / `15:30` | IST session |
| `MIS_SQUARE_OFF_TIME` | `15:15` | auto square-off |
| `MIS_CUTOFF_NEW_ORDERS` | `15:15` | intraday entry cutoff |
| `REPLAY_MODE` | `false` | simulate live trading anytime |
| `ALLOWED_ORIGINS` | localhost dev origins | CORS |
| `ALLOW_ANONYMOUS` | `true` | shared local account without login |
| `COOKIE_SECURE` | `false` | set true behind HTTPS |
| `JWT_SECRET` | built-in default | **change for non-local use** |
| `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` | Ollama defaults | OpenAI-compatible LLM |
| `AGENTMEMORY_URL` / `AGENTMEMORY_SECRET` | `http://localhost:3111` / empty | optional memory service |

Copy `.env.example` → `.env` and edit. Config is loaded once at import time; restart
after changes.

## Where things live at runtime

| Artifact | Dev | Frozen EXE |
|---|---|---|
| DB | `./stock_sim.db` | `data/stock_sim.db` beside EXE |
| Log | console | `startup.log` beside EXE |
| Knowledge graph | `data/stock_graph.json` | same |
| Frontend | `frontend/dist` | bundled in `_MEIPASS` |
| `.env` | repo root | beside EXE (falls back to bundled copy) |

## Troubleshooting

| Symptom | Check |
|---|---|
| Quotes never update | network/yfinance; `POST /api/market/refresh`; scheduler running |
| "database is locked" | WAL/busy_timeout should prevent it; avoid two app instances |
| Charts empty | run history backfill; check `price_history` for the symbol |
| Orders rejected "no real quote" | refresh quotes first; symbol must be active |
| Login loops / 401 | clear `auth_token` in localStorage; anonymous mode should recover |
| AI errors | `/ai/test-connection`; LLM base URL/key/model |
| EXE won't start | read `startup.log` beside it; port 8000 may be in use |
| Stale memory graph | `python scripts/build_memory_graph.py` |
