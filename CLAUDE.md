# CLAUDE.md

This repository uses a shared, tool-agnostic agent guide.

**Read [`AGENTS.md`](AGENTS.md) first.** It contains the project summary, the
progressive-disclosure reading table, the non-negotiable engineering rules, and the
commands for running, testing and building.

For task-specific context, open only the relevant file under
[`docs/memory-graph/`](docs/memory-graph/README.md):

- `01-system.md` — architecture and runtime flow
- `02-backend.md` — backend modules and services
- `03-data-model.md` — tables, units, invariants
- `04-api.md` — API contract
- `05-frontend.md` — routes, pages, state
- `06-runtime-rules.md` — market clock, orders, scheduler
- `07-ai.md` — LLM trader, debate, knowledge graph
- `08-ops.md` — run/test/build/EXE
- `09-conventions.md` — conventions and gotchas
- `10-change-map.md` — "change X → edit Y"

`docs/memory-graph/graph.json` is a machine-readable graph of files and imports, plus
generated endpoint/table/route/job indexes. Regenerate with
`python scripts/build_memory_graph.py` after structural changes.

Key invariants: money is integer paise; every fill goes through
`backend/app/services/execution_service.py::execute_order`; only `providers/` imports
yfinance; user-owned queries filter by `user_id`; the ledger and trades are append-only;
timestamps are stored UTC and evaluated in IST; never invent synthetic price history.
