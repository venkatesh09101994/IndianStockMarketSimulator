# 09 — Conventions & gotchas

## Money

- Store/transport **integer paise** internally: DB `BigInteger`, service math, provider
  output.
- Convert to rupees only in Pydantic schemas / API responses / UI.
- Never use floats for stored money. Percentages may be floats.
- Rounding: `round(paise / 100, 2)` at the boundary.

## Time

- Store UTC (`datetime.now(timezone.utc)`).
- Evaluate market rules in IST via `market_clock.get_ist_now()`.
- `positions.trade_date` / `snapshots.date` are IST `YYYY-MM-DD` strings.
- Frontend: use `utils/datetime.ts` helpers, not raw `new Date(ts)`.

## Execution

- One fill path: `execute_order`. Do not add a second "quick trade" implementation.
- Order placement validates everything server-side. The UI is not a trust boundary.
- Resting orders snapshot the market at placement; don't fill on pre-existing extremes.
- Preserve the `trades.order_id` unique index; it prevents double fills.

## Data

- Append-only: `wallet_transactions`, `trades`. Corrections are new rows.
- No synthetic candles. If data is missing, return empty and let the UI say so.
- Only `providers/` imports yfinance. Everything else reads stored data.
- Always filter user-owned rows by `user_id`.
- Store prices/amounts in paise consistently; do not mix units in one column.
- Money-mutating service functions are wrapped with `@synchronized` from
  `services/trading_lock.py` (re-entrant lock; safe to nest).
- The frontend never invents prices: if a quote is missing, disable the trade
  action and show an explicit state instead of a fallback number.
- Tests: never rely on the real `.env`/DB; `backend/tests/conftest.py` sets up an
  isolated temp database with `TESTING=1`.

## Auth & security

- `ALLOW_ANONYMOUS=true` is for local desktop use. Set `false` + a unique
  `JWT_SECRET` for anything network-exposed.
- Cookies are `httpOnly`; set `COOKIE_SECURE=true` behind HTTPS.
- LLM keys are masked on read (`reveal=True` only internally).
- Security headers are added in `main.py` middleware; keep them.
- Do not log secrets or full API keys.

## Market rules

- Respect holidays and the 15:15 MIS cutoff.
- DAY orders expire at the next 15:30; GTT ≈ 1 year.
- Release `blocked_amount` on every non-fill terminal state.
- Startup catch-up must keep working after any expiry/square-off change.

## Backend style

- Routers thin; services own logic.
- Type hints on service signatures; Pydantic for I/O.
- Raise `HTTPException` with human-readable `detail`.
- Background jobs catch/log; never kill the scheduler.
- `ruff check backend` must stay clean for F401/F841/F811/F821.

## Frontend style

- Function components + hooks; no class components.
- Tailwind utilities; zinc/slate/emerald palette; `lucide-react` icons.
- Prefer existing patterns in neighbouring pages.
- Keep API calls in pages/components; shared state only in Zustand when cross-page.
- `npm --prefix frontend run build` must pass (TypeScript is strict).

## Known warnings (not bugs)

`npm run lint` reports React advisories that predate the memory graph:

- `set-state-in-effect` in several pages (synchronous state in effects).
- `exhaustive-deps` on a few effects.
- `static-components` in `StockAreaChart` (inner render helpers).
- `refs` in `Topbar` (ref read during render).

Do not "fix" these by large refactors unless the task asks; they are behavioural, not
dead code. Unused-variable warnings have been cleaned to zero.

## Repository gotchas

- `frontend/dist/`, `build/`, `*.db`, `*.exe` (except `dist/StockMarketSimulator.exe`)
  are gitignored.
- `dist/StockMarketSimulator.exe` is committed intentionally; Git warns it is >50 MB.
- `git add -A` is safe for the repo but **never** stage `dist/.env`, `startup.log` or
  `dist/data`.
- The FastAPI SPA fallback serves real files from `frontend/dist`; adding a new public
  asset means putting it in `frontend/public`.
- Route declaration order matters: literal `/stocks/compare` before `/stocks/{symbol}`.
- SQLite is single-writer; keep transactions short and rely on WAL.

## When in doubt

1. Read the focused doc and the named service.
2. Match the nearest existing pattern.
3. Add a test for money/order invariants.
4. Regenerate the memory graph and run the checks.
