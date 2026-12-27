# 06 — Runtime rules

## Clock and market hours

Source: `backend/app/services/market_clock.py`.

| Rule | Value |
|---|---|
| Timezone | `Asia/Kolkata` (IST), stored UTC |
| Session | 09:15–15:30 IST, Mon–Fri |
| Holidays | `market_holidays` table (IST dates) |
| MIS new orders | blocked at/after 15:15 IST |
| MIS square-off | 15:15 IST |
| DAY order expiry | next 15:30 IST close |
| GTT expiry | ≈ 1 year |
| Replay | `app_state.replay_mode=true` allows trading outside hours |

`is_market_open()` = weekday, not holiday, inside session, not replay-overridden logic.
`is_mis_allowed()` additionally enforces the intraday cutoff.

## Concurrency & money safety

- `services/trading_lock.py` exposes a process-wide `RLock` and `@synchronized`.
  `place_order`, `cancel_order`, `expire_pending_orders`, `reject_pending_order`,
  `execute_order`, `run_order_engine` and the square-off jobs run under it so
  cash/blocked-amount read-modify-write sequences cannot interleave.
- `execute_order` additionally claims the order with a conditional
  `UPDATE ... WHERE status='PENDING'`; a stale object (e.g. cancelled by another
  session) cannot fill or double-release blocked funds.
- SL-M gap fills that need more cash than was blocked are moved to `REJECTED`
  (reason recorded) and their block is released instead of retrying forever.
- Square-off never invents a price: positions without a positive stored quote are
  skipped and retried; stale (earlier-session) positions are now closed by the
  daily square-off job too, targeting their original `trade_date`.
- AI connection tests only send the stored API key to the stored base URL; a new
  URL requires its own key and only `http(s)` URLs are accepted.

## Order lifecycle

```text
place_order()
  validate (symbol, qty, price, market hours, buying power, MIS cutoff)
  block cash (orders.blocked_amount) + ledger ORDER_BLOCK
  MARKET  ──▶ execute_order() ──▶ EXECUTED + Trade + ledger
  LIMIT/SL ─▶ PENDING ──(order engine each minute)──▶ EXECUTED
                    ├─ cancel (user)      → CANCELLED, release block
                    ├─ expiry (15:30/1y)  → EXPIRED, release block
                    └─ reject             → REJECTED, release block
```

Statuses: `PENDING | EXECUTED | CANCELLED | REJECTED | EXPIRED`.
Trade reasons: `USER | LIMIT_HIT | SL_HIT | SQUARE_OFF | GAP_FILL`.

### Fill price rules

- MARKET → current quote price; **reject if no real quote exists** (no fallback price).
- LIMIT → current price when marketable, else the limit price at fill time.
- SL-M → trigger price / current price, never a session extreme.
- Resting orders snapshot `placed_price`, `placed_day_high`, `placed_day_low` so a fill
  cannot use a high/low that predates the order.

### Execution invariants

`execution_service.execute_order` is the single transaction that:

1. re-checks the order is still pending and not double-filled;
2. computes charges and cash movement;
3. updates/creates holding (CNC) or position (MIS);
4. creates exactly one `Trade` (`uix_trades_order_id`);
5. appends ledger rows and releases/consumes blocked cash;
6. updates `accounts.realized_pnl_total` when closing.

## Products

| Product | Leverage | Storage | Close |
|---|---|---|---|
| CNC delivery | 1× cash | `holdings` | user sells anytime |
| MIS intraday | 5× (20% margin) | `positions` per trade date | auto 15:15, or user |

MIS supports long and short (`net_quantity` can be negative). Realized P&L is booked on
close; blocked margin is released.

## Charges

`services/charges.py` models Indian discount-broker costs: brokerage, STT, exchange
transaction, GST, SEBI, stamp. `FLAT_FEE_PAISE` is a config override (default 0).
The frontend estimate in `utils/charges.ts` should stay in sync.

## Scheduler jobs (`backend/app/jobs/scheduler.py`)

| Id | Trigger | Job |
|---|---|---|
| `refresh_quotes` | every `PRICE_REFRESH_SECONDS` (60s) | fetch quotes; extend/reset day high/low by IST day |
| `order_engine` | every `ORDER_ENGINE_SECONDS` (60s), market open | fill resting LIMIT/SL |
| `square_off_mis` | Mon–Fri 15:15 IST | square off open MIS |
| `daily_snapshot` | Mon–Fri 15:35 IST | daily portfolio snapshot |
| `ai_auto_trader` | every 5 min, market open or replay | guardrailed AI trades |
| `expire_day_orders` | Mon–Fri 15:30 IST | expire DAY/GTT, release blocked cash |
| `refresh_daily_history` | Mon–Fri 16:00 IST | upsert 1y daily candles + metrics |
| `refresh_company_info` | Mon–Fri 16:30 IST | company metadata |
| `purge_minute_candles` | daily 02:00 IST | trim old 1m candles |

Scheduler defaults: `max_instances=1`, `coalesce=True`, `misfire_grace_time=300`.
Jobs catch exceptions so one failure cannot kill the scheduler.

## Quote refresh

- Runs even when the market is closed so the UI timestamp is not stale.
- Day high/low only extend within the same IST day; otherwise reset.
- Ticker/holdings values derive from `latest_quotes`.

## Replay mode

- Toggled via `POST /admin/replay/start|stop` or Settings.
- `ReplayProvider` plays stored candles as live prices and falls back to yfinance.
- Allows order placement outside market hours for demos; MIS rules still apply where
  implemented.

## Startup catch-up

`main.py` lifespan closes stale MIS positions and expires missed orders from days the
process was not running, releasing blocked cash. Preserve this when changing expiry or
square-off logic.

## Change checklist

- Order rules → `order_service.py` (validation/expiry) + `execution_service.py` (fills).
- Market times → `config.py` + `market_clock.py`.
- New scheduled work → `scheduler.py` + document it here.
- Charges → `charges.py` + `frontend/src/utils/charges.ts`.
