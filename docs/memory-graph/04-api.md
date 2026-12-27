# 04 — API

Base URL: `/api` (dev server also serves `/docs` for OpenAPI).
Full generated table: `00-index.generated.md` → *API endpoints*.

## Conventions

| Topic | Rule |
|---|---|
| Auth | JWT in httpOnly cookie and/or `Authorization: Bearer <token>`. |
| Anonymous mode | `ALLOW_ANONYMOUS=true` falls back to the shared local user. |
| Money | Request/response **rupees** in schemas; backend stores paise. |
| Errors | `{ "detail": "..." }` with 400/401/403/404/409. |
| Pagination | None; lists are small. Optional `?status=` / `?search=` filters. |
| Content type | JSON except CSV exports. |

## Endpoint groups

### Auth — `/auth`

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/signup` | name/email/password → token + user |
| POST | `/auth/login` | credentials → token + user |
| POST | `/auth/logout` | clears cookie |
| GET | `/auth/me` | current user + cash/starting balance |

### Stocks & market — root of `/api`

| Method | Path | Notes |
|---|---|---|
| GET | `/stocks` | list with quote; `?search=&sector=&sort=` |
| GET | `/stocks/{symbol}` | detail + quote + `in_watchlist` |
| GET | `/stocks/{symbol}/history?range=1D|7D|1M|6M|1Y|ALL` | real stored candles only |
| GET | `/stocks/compare?symbols=A,B` | comparison series |
| GET | `/stocks/search/online?q=` | yfinance symbol search (auth) |
| POST | `/stocks/add` | onboard symbol (auth) |
| POST | `/market/refresh` | force quote refresh (auth) |
| GET | `/market/status` | open/closed/replay + timestamps |
| GET | `/market/ticker` | ticker items |

**Order matters**: declare literal routes before `/{symbol}`.

### Orders — `/orders`

| Method | Path | Notes |
|---|---|---|
| POST | `/orders` | body: symbol, side, qty, product, type, limit/trigger price |
| GET | `/orders?status=` | newest first |
| DELETE | `/orders/{id}` | cancel pending; releases blocked cash |

Order types: `MARKET`, `LIMIT`, `SL_M`. Products: `CNC` (delivery), `MIS` (intraday).
Validity: `DAY`, `GTT`.

### Portfolio — `/portfolio`

`/summary`, `/holdings`, `/positions`, `/trades`, `/allocation`, `/snapshots`,
`/wallet`, `/export/trades`, `/export/holdings`, `/benchmark?range=1M`.

Summary shape (rupees): `cash_balance`, `holdings_value`, `invested`,
`total_equity`, `realized_pnl`, `unrealized_pnl`, `total_return_pct`,
`starting_balance`, `day_pnl`.

### Watchlist — `/watchlist`

`GET /watchlist`, `POST /watchlist/{symbol}`, `DELETE /watchlist/{symbol}`.

### Insights — `/insights`

`GET /insights`, `GET /insights/movers` → gainers/losers/high-return + disclaimer.

### Admin — root of `/api`

| Method | Path | Notes |
|---|---|---|
| POST | `/admin/replay/start` | enable replay mode |
| POST | `/admin/replay/stop` | disable |
| POST | `/account/reset` | optional `{ "amount": 250000 }`; default ₹1,00,000; range ₹1–₹100 crore |

Reset wipes trades/orders/holdings/positions/watchlist/snapshots/AI decisions and sets
cash + `starting_balance` to the requested amount; writes a `RESET` ledger row.

### AI — `/ai`

`POST /analyze`, `POST /execute`, `GET /history`, `GET|POST /config`,
`POST /test-connection`, `POST /debate`, `POST /evaluate`, `GET /accuracy`,
`GET /status`. Details → `07-ai.md`.

### Knowledge graph — `/graph`

`POST /build`, `GET /stats`, `GET /neighbors/{symbol}`, `GET /full`.

### Backtest — `/backtest`

`POST /run` → `{symbol, strategy, params, period_days}`.

## Status codes used

| Code | When |
|---|---|
| 200 | normal read/update |
| 201 | created (signup/order, where applicable) |
| 400 | invalid amount, insufficient funds, bad order, market closed |
| 401 | no/invalid credentials when anonymous mode is off |
| 404 | unknown stock/order |
| 409 | duplicate/conflicting state (e.g. duplicate watchlist) |

## Adding an endpoint

1. Put it in the right `api/*.py` router (or add a router and include it in
   `api/__init__.py`).
2. Declare literal paths before dynamic `{param}` paths.
3. Use `Depends(get_db)` and `Depends(get_current_user)` as needed.
4. Validate money in paise internally; return rupee schemas.
5. Add tests and regenerate `graph.json`.
