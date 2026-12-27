# 05 — Frontend

## Stack

React 19 · TypeScript · Vite · Tailwind CSS 4 · React Router 7 · TanStack Query 5 ·
Zustand 5 · Axios · Recharts + lightweight-charts · lucide-react.

## Entry & data flow

```text
main.tsx → QueryClientProvider → App.tsx (BrowserRouter)
  App startup: checkAuth() + POST /market/refresh → window event "market-refreshed"
  api/client.ts: baseURL '/api', withCredentials, Bearer token, one-shot 401 retry
  Pages call api.* directly; a few use TanStack Query for caching
```

The frontend never calls Yahoo Finance or the LLM; only `/api/*`.

## Routes

| Path | Page | Purpose |
|---|---|---|
| `/` | `Dashboard` | equity summary, holdings/positions, insights |
| `/stocks` | `StocksScreener` | search/sector/sort table, watchlist, quick order |
| `/stocks/:symbol`, `/stock/:symbol` | `StockDetail` | quote, chart, stats, trade |
| `/trade/:symbol` | `TradePage` | full order ticket |
| `/portfolio` | `Portfolio` | holdings/positions/allocation/performance |
| `/orders` | `Orders` | order book + cancel |
| `/watchlist` | `Watchlist` | saved symbols |
| `/insights` | `Insights` | movers + sector heatmap |
| `/settings` | `Settings` | replay, reset funds, LLM/AI config |
| `/ai-trader` | `AITrader` | status/history/accuracy/analyze |
| `/knowledge-graph` | `KnowledgeGraph` | force-directed relationships |
| `/backtest` | `Backtest` | strategy run + equity curve |

Unknown paths redirect to `/`. `ProtectedRoute` only waits for `isLoading`; anonymous
mode always allows access.

## Pages (what lives where)

| File | Key UI |
|---|---|
| `pages/Dashboard.tsx` | stat cards, charts, holdings/positions tables, sell modal |
| `pages/StocksScreener.tsx` | cached filters (`SCR_CACHE`), online search, order modal |
| `pages/StockDetail.tsx` | `StockAreaChart`, quote stats, watchlist toggle, order modal |
| `pages/TradePage.tsx` | side/type/product/qty/price, charge preview, submit |
| `pages/Portfolio.tsx` | summary, allocation pie, trades/holdings tables |
| `pages/Orders.tsx` | status filter, cancel |
| `pages/Insights.tsx` | movers cards, sector heatmap |
| `pages/Settings.tsx` | replay toggle, reset (input disabled until Reset Funds), LLM + AI config |
| `pages/AITrader.tsx` | connection status/latency, analyze, history, accuracy |
| `pages/KnowledgeGraph.tsx` | cached graph + simulated force layout |
| `pages/Backtest.tsx` | form + Recharts equity curve |
| `pages/Login.tsx` | optional login/signup with brand panel |

## Components

| Area | Files |
|---|---|
| Layout | `Layout`, `Sidebar`, `Topbar`, `TickerBar` |
| Charts | `StockAreaChart` (timeframe + loading/empty states) |
| Trading | `OrderModal`, `SellConfirmationModal` |
| Common | `CompanyLogo`, `SMLogo` |

## State

| Store/utility | Purpose |
|---|---|
| `store/useAuthStore.ts` | user, token, loading, login/signup/logout/checkAuth, `updateUserBalance(cash, starting?)` |
| `store/useNotificationStore.ts` | local notifications, dedupe, localStorage |
| `api/client.ts` | token header + stale-token retry |
| `utils/charges.ts` | client-side charge estimate (mirror of backend) |
| `utils/datetime.ts` | IST parsing/formatting (`parseBackendDate`, `timeAgo`) |

Pattern: local `useState` + direct `api.get/post` for page data; Zustand only for
cross-page auth/notification state.

## Styling

- Tailwind utility classes, zinc/slate/emerald palette.
- Rounded cards (`rounded-3xl`), soft borders, `text-xs` labels.
- Use `lucide-react` icons; avoid adding new icon libraries.

## Adding a page

1. Create `frontend/src/pages/MyPage.tsx` exporting `MyPage`.
2. Add a `<Route>` in `App.tsx`.
3. Add a nav item in `components/layout/Sidebar.tsx` (icon + label).
4. Use `api` for data; keep money formatting in rupees.
5. Run lint + build; regenerate the memory graph (route list is generated).

## Gotchas

- `parseBackendDate` treats backend timestamps as UTC; don't use raw `new Date`.
- The app fires `POST /market/refresh` on mount; listen for `market-refreshed` if a view
  needs to re-fetch after refresh.
- Avoid reading a ref during render (existing Topbar warning).
- Keep money as numbers in rupees in the UI; send rupees to the API.
