# GitHub Copilot instructions

Start with [`AGENTS.md`](../AGENTS.md). It is the shared entrypoint for all AI agents and
contains the reading map, invariants and commands.

Use `docs/memory-graph/` for task-focused context instead of scanning the repository:

- `00-index.generated.md` — endpoints, tables, routes, jobs, settings, inventory
- `01-system.md` … `10-change-map.md` — one concern per file
- `graph.json` — machine-readable file/import graph

Quick rules:

- Money and prices are integer **paise** in the backend/DB; convert to rupees at the API/UI boundary.
- All fills go through `backend/app/services/execution_service.py::execute_order`.
- Only `backend/app/providers/` may import yfinance.
- Filter every user-owned query by `user_id`; keep `wallet_transactions`/`trades` append-only.
- Timestamps stored UTC, market rules in IST.
- Never synthesize market history.
- After structural changes run `python scripts/build_memory_graph.py`.
