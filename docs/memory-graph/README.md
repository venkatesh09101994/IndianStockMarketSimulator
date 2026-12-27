# Project Memory Graph

A small, progressive-disclosure knowledge base for AI coding agents. The goal is to
let a model understand the project with **thousands of tokens instead of hundreds of
thousands** by loading one focused slice at a time.

## Files

| File | Kind | Use |
|---|---|---|
| `../../AGENTS.md` | curated | Entrypoint, invariants, commands. Always read first. |
| `00-index.generated.md` | generated | One-shot overview: endpoints, tables, routes, jobs, inventory. |
| `graph.json` | generated | Machine-readable graph (nodes/edges + indexes). Query, don't dump. |
| `01-system.md` | curated | Architecture, runtime flow, directory map. |
| `02-backend.md` | curated | Backend module map, request lifecycle, where to add code. |
| `03-data-model.md` | curated | Tables, relationships, units, invariants. |
| `04-api.md` | curated | API conventions and endpoint groups. |
| `05-frontend.md` | curated | Routes, pages, state, components, data flow. |
| `06-runtime-rules.md` | curated | Market clock, order lifecycle, scheduler jobs, replay. |
| `07-ai.md` | curated | LLM trader, multi-agent debate, accuracy, knowledge graph. |
| `08-ops.md` | curated | Run, test, lint, build EXE, env vars, troubleshooting. |
| `09-conventions.md` | curated | Code conventions, invariants, gotchas. |
| `10-change-map.md` | curated | "I want to change X → edit Y" lookup. |

## Reading strategy

1. `AGENTS.md`
2. `00-index.generated.md` (or just its relevant section)
3. One numbered doc for the task
4. Open the 2–5 source files named there

Do not load all docs at once. Each numbered doc is intentionally under ~1,200 tokens.

## graph.json schema

```jsonc
{
  "schema": "project-memory-graph/v1",
  "project": { "name", "version", "stack", "domain", "money_unit" },
  "entrypoints": [{ "path", "role" }],
  "stats": { "source_files", "all_files", "edges", "endpoints", "tables",
              "routes", "jobs", "total_loc" },
  "hotspots": [{ "file", "imported_by" }],
  "endpoints": [{ "method", "path", "function", "file" }],
  "tables": [{ "name", "model", "file", "columns", "foreign_keys" }],
  "routes": [{ "path", "component" }],
  "jobs": [{ "id", "function", "trigger" }],
  "settings": { "SETTING_NAME": default },
  "nodes": [{ "id", "layer", "kind", "loc", "purpose?", "symbols?" }],
  "edges": [{ "from", "to", "type": "imports" }],
  "fingerprint": "16-char content hash"
}
```

`id`/`from`/`to` are repo-relative POSIX paths. The fingerprint changes when the
node/edge set changes, which makes stale graphs easy to detect.

## Regenerating

```powershell
python scripts/build_memory_graph.py
python scripts/build_memory_graph.py --check
```

The generator uses only the Python standard library. It does not need the app's
dependencies installed. Regenerate after structural changes (modules, endpoints,
tables, routes, jobs); curated docs are edited by hand.

## Adding a new doc

- Keep it focused on one concern.
- Prefer tables and terse bullets over prose.
- Link to source files with repo-relative paths.
- Add it to the reading table in `AGENTS.md` and the list above.
