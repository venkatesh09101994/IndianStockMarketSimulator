#!/usr/bin/env python3
"""Build the project memory graph used by AI coding agents.

Outputs (both are committed):

    docs/memory-graph/graph.json              machine-readable nodes + edges
    docs/memory-graph/00-index.generated.md   compact human/LLM quick index

Usage::

    python scripts/build_memory_graph.py          # regenerate
    python scripts/build_memory_graph.py --check  # fail if outputs are stale

The generator only uses the standard library so it works in a bare checkout.
Regenerate it after adding/removing modules, routes, endpoints, tables or jobs.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "memory-graph"
GRAPH_FILE = DOCS / "graph.json"
INDEX_FILE = DOCS / "00-index.generated.md"

SKIP_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    ".idea",
    ".vscode",
    "data",
}
SKIP_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".webp",
    ".exe", ".dll", ".db", ".sqlite", ".sqlite3", ".log", ".lock",
    ".pyc", ".woff", ".woff2", ".ttf", ".map",
}
# Generated outputs must not be inputs to the graph, otherwise the index's own
# line count changes the stats it prints and --check can never be stable.
SKIP_NAMES = {".env", "package-lock.json", "graph.json", "00-index.generated.md"}

# Short, hand-written purposes. The generator falls back to docstrings/headings
# for anything not listed here.
PURPOSE = {
    "run.py": "Desktop launcher: runs uvicorn in a thread and opens a maximized pywebview window.",
    "build_exe.py": "Builds the frontend then packages the one-file Windows EXE with PyInstaller.",
    "update_indian_stocks.py": "Maintenance script to refresh the NIFTY/Indian stock seed list.",
    "StockMarketSimulator.spec": "PyInstaller spec bundling backend, frontend, .env and seed data.",
    "architecture.md": "Original design blueprint and phase plan (historical reference).",
    "backend/app/main.py": "FastAPI app, lifespan startup (seed/migrate/refresh/expiry), security headers, SPA serving.",
    "backend/app/config.py": "Env-backed Settings (cash, margin, market hours, auth, LLM defaults).",
    "backend/app/db.py": "SQLAlchemy engine/session; SQLite path resolution + WAL/busy_timeout pragmas.",
    "backend/app/db_migrate.py": "Additive SQLite migrations for columns/indexes added after v1.",
    "backend/app/api/__init__.py": "Aggregates every router under the /api prefix.",
    "backend/app/api/auth.py": "Signup, login, logout and current-user endpoints.",
    "backend/app/api/stocks.py": "Stock list/detail/history/compare/search/add plus market refresh/status/ticker.",
    "backend/app/api/orders.py": "Place, list and cancel paper-trading orders.",
    "backend/app/api/portfolio.py": "Summary, holdings, positions, trades, allocation, snapshots, wallet, CSV exports, benchmark.",
    "backend/app/api/watchlist.py": "Watchlist list/add/remove.",
    "backend/app/api/insights.py": "Market movers/insights endpoint.",
    "backend/app/api/admin.py": "Replay-mode toggles and account reset with custom capital.",
    "backend/app/api/ai.py": "AI analyze/execute/config/test/debate/evaluate/accuracy/status endpoints.",
    "backend/app/api/graph.py": "Stock knowledge-graph build/stats/neighbors/full endpoints.",
    "backend/app/api/backtest.py": "Strategy backtest endpoint.",
    "backend/app/api/deps.py": "Shared dependencies: DB session and current user (anonymous fallback).",
    "backend/app/services/trading_lock.py": "Process-wide RLock + @synchronized decorator serializing cash/order mutations.",
    "backend/app/services/execution_service.py": "The ONE order-fill transaction: cash, holdings/positions, trade and ledger.",
    "backend/app/services/order_service.py": "Order validation, placement, cancellation and DAY/GTT expiry.",
    "backend/app/services/order_engine.py": "Fills resting LIMIT/SL-M orders from fresh quotes.",
    "backend/app/services/square_off.py": "MIS auto square-off and startup stale-position cleanup.",
    "backend/app/services/portfolio_service.py": "P&L, holdings, positions and sector-allocation math.",
    "backend/app/services/charges.py": "Indian brokerage, STT, exchange/GST/stamp charge model.",
    "backend/app/services/market_clock.py": "IST clock, market-open checks, holidays and replay mode.",
    "backend/app/services/snapshot_service.py": "Daily portfolio value snapshots.",
    "backend/app/services/history_service.py": "Real candle backfill/upsert, derived quote metrics, retention purge.",
    "backend/app/services/insights_service.py": "Gainers/losers/momentum scan used by the Insights page.",
    "backend/app/services/stock_onboard.py": "Online symbol search and adding new stocks.",
    "backend/app/services/stock_graph.py": "Builds/persists the sector + correlation knowledge graph.",
    "backend/app/services/ai_trader.py": "Single-symbol LLM analysis and decision execution.",
    "backend/app/services/ai_auto_trader.py": "Scheduled watchlist trading with confidence/trade-count guardrails.",
    "backend/app/services/ai_config.py": "DB-backed LLM/AI settings with secret masking.",
    "backend/app/services/multi_agent.py": "Bull/bear/judge multi-agent debate.",
    "backend/app/services/agentmemory.py": "Optional external agentmemory client (recall/remember).",
    "backend/app/services/backtest.py": "SMA-crossover and RSI backtests over stored candles.",
    "backend/app/services/auth_service.py": "bcrypt password hashing and JWT create/decode.",
    "backend/app/providers/base.py": "PriceProvider interface (quotes/history/company info).",
    "backend/app/providers/yfinance_provider.py": "yfinance implementation of PriceProvider, converts to paise.",
    "backend/app/providers/replay_provider.py": "Replays stored candles as live quotes, falling back to yfinance.",
    "backend/app/jobs/scheduler.py": "APScheduler jobs: quotes, order engine, square-off, snapshots, AI, history, expiry.",
    "backend/app/seed/seeder.py": "Idempotent seed of stocks, holidays and the local demo user.",
    "backend/app/models/stock.py": "stocks, latest_quotes and price_history tables.",
    "backend/app/models/user.py": "users table and relationship graph root.",
    "backend/app/models/account.py": "accounts: cash, starting balance, realized P&L (paise).",
    "backend/app/models/order.py": "orders: lifecycle, prices, validity, expiry, blocked funds.",
    "backend/app/models/trade.py": "trades: immutable fills, charges, realized P&L.",
    "backend/app/models/holding.py": "holdings: CNC positions per user+stock.",
    "backend/app/models/position.py": "positions: per-day MIS long/short with margin.",
    "backend/app/models/wallet.py": "wallet_transactions: append-only cash ledger.",
    "backend/app/models/snapshot.py": "portfolio_snapshots: daily equity curve.",
    "backend/app/models/watchlist.py": "watchlist_items: user+stock unique rows.",
    "backend/app/models/ai_decision.py": "ai_decisions: analysis, debate, execution and outcome scoring.",
    "backend/app/models/app_state.py": "app_state: key/value runtime flags (replay, AI config).",
    "backend/app/models/holiday.py": "market_holidays: NSE holiday dates.",
    "backend/app/utils/time.py": "Small IST/time helpers.",
    "backend/tests/test_simulation.py": "End-to-end API flow: auth, order, portfolio, reset.",
    "backend/tests/test_history_and_expiry.py": "Real-history candle math and order-expiry tests.",
    "backend/tests/test_trading_safety.py": "Regression tests: stale fills, square-off, SL-M gap, backtest dedupe, AI key safety, validation.",
    "backend/tests/conftest.py": "Pytest bootstrap: temp DB + TESTING mode (no network or scheduler).",
    "scripts/build_memory_graph.py": "Generates graph.json and 00-index.generated.md; --check verifies freshness.",
    "AGENTS.md": "AI entrypoint: reading map, invariants, commands.",
    "docs/ci-workflow.yml": "CI workflow template (copy to .github/workflows/ci.yml with a workflow-scoped token).",
    "docs/memory-graph-workflow.yml": "Memory-graph freshness workflow template (copy to .github/workflows/ with a workflow-scoped token).",
    "frontend/src/App.tsx": "React Router tree and startup market refresh.",
    "frontend/src/main.tsx": "React root + TanStack Query client.",
    "frontend/src/api/client.ts": "Axios instance (baseURL /api, credentials, token + 401 retry).",
    "frontend/src/pages/Dashboard.tsx": "Portfolio overview, holdings/positions cards, insights.",
    "frontend/src/pages/StocksScreener.tsx": "Stock table with search/sector/sort, watchlist and order modal.",
    "frontend/src/pages/StockDetail.tsx": "Quote, chart, key stats, watchlist and trade actions.",
    "frontend/src/pages/TradePage.tsx": "Order ticket (market/limit/SL, CNC/MIS).",
    "frontend/src/pages/Portfolio.tsx": "Holdings, positions, allocation and performance.",
    "frontend/src/pages/Orders.tsx": "Order book with status filters and cancellation.",
    "frontend/src/pages/Watchlist.tsx": "Saved symbols with quick trade/remove.",
    "frontend/src/pages/Insights.tsx": "Market movers and sector heatmap.",
    "frontend/src/pages/Settings.tsx": "Replay mode, reset funds (custom amount), LLM and AI trader config.",
    "frontend/src/pages/AITrader.tsx": "AI status, analysis history, accuracy and trigger controls.",
    "frontend/src/pages/KnowledgeGraph.tsx": "Force-directed stock relationship graph.",
    "frontend/src/pages/Backtest.tsx": "Strategy backtest form and equity curve.",
    "frontend/src/pages/Login.tsx": "Optional login/signup screen (anonymous mode still works).",
    "frontend/src/components/layout/Layout.tsx": "Sidebar + topbar + ticker shell.",
    "frontend/src/components/layout/Sidebar.tsx": "Icon navigation rail.",
    "frontend/src/components/layout/Topbar.tsx": "Search, market status, notifications, balance.",
    "frontend/src/components/layout/TickerBar.tsx": "Scrolling price ticker.",
    "frontend/src/components/charts/StockAreaChart.tsx": "Price chart with timeframe/mode toggles and states.",
    "frontend/src/components/trading/OrderModal.tsx": "Quick buy/sell modal with charge estimate.",
    "frontend/src/components/trading/SellConfirmationModal.tsx": "Sell quantity + realized P&L receipt.",
    "frontend/src/components/common/CompanyLogo.tsx": "Deterministic symbol badge/logo.",
    "frontend/src/components/common/SMLogo.tsx": "App logo mark.",
    "frontend/src/store/useAuthStore.ts": "Zustand auth/user/balance state with 401-safe checks.",
    "frontend/src/store/useNotificationStore.ts": "Local notifications (day close etc.) persisted to localStorage.",
    "frontend/src/utils/charges.ts": "Frontend charge estimate mirroring backend charges.",
    "frontend/src/utils/datetime.ts": "IST date/time parsing and relative formatting.",
}

ENTRYPOINTS = [
    {"path": "run.py", "role": "Desktop EXE launcher (pywebview window, maximized)"},
    {"path": "backend/app/main.py", "role": "FastAPI application + lifespan"},
    {"path": "backend/app/api/__init__.py", "role": "API router aggregation (/api)"},
    {"path": "frontend/src/main.tsx", "role": "React entrypoint"},
    {"path": "frontend/src/App.tsx", "role": "Route table"},
    {"path": "build_exe.py", "role": "Portable EXE build"},
]


def kind_of(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".py":
        return "python"
    if suffix in {".ts", ".tsx"}:
        return "typescript"
    if suffix in {".js", ".jsx"}:
        return "javascript"
    if suffix == ".md":
        return "markdown"
    if suffix == ".json":
        return "json"
    if suffix == ".css":
        return "css"
    if suffix == ".html":
        return "html"
    if suffix == ".csv":
        return "data"
    if suffix in {".yml", ".yaml"}:
        return "yaml"
    return "config"


def layer_of(rel: Path) -> str:
    first = rel.parts[0] if rel.parts else ""
    return {
        "backend": "backend",
        "frontend": "frontend",
        "docs": "docs",
        "scripts": "tooling",
    }.get(first, "root")


def iter_source_files():
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.name in SKIP_NAMES or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        yield path, rel


def line_count(path: Path) -> int:
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def first_heading(path: Path) -> str:
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return ""


def module_index(files) -> dict[str, str]:
    index: dict[str, str] = {}
    for path, rel in files:
        if rel.suffix != ".py":
            continue
        posix = rel.as_posix()
        if posix.startswith("backend/"):
            module = posix[len("backend/") : -3].replace("/", ".")
            if module.endswith(".__init__"):
                module = module[: -len(".__init__")]
            index[module] = posix
        elif "/" not in posix:
            index[posix[:-3]] = posix
    return index


def resolve_py_module(module: str, index: dict[str, str]) -> str | None:
    if not module:
        return None
    if module.endswith(".__init__"):
        module = module[: -len(".__init__")]
    candidate = index.get(module)
    if candidate:
        return candidate
    return index.get(module + ".__init__")


def python_edges(rel: Path, tree: ast.AST, index: dict[str, str]) -> set[str]:
    targets: set[str] = set()
    module = rel.as_posix()
    if not module.startswith("backend/"):
        return targets
    current = module[len("backend/") : -3].replace("/", ".")
    package = current.rsplit(".", 1)[0] if not current.endswith(".__init__") else current[: -len(".__init__")]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                target = resolve_py_module(alias.name, index)
                if target:
                    targets.add(target)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".") if package else []
                drop = node.level - 1
                if drop:
                    base = base[:-drop] if drop <= len(base) else []
                parts = base + ([node.module] if node.module else [])
                resolved = ".".join(parts)
            else:
                resolved = node.module or ""
            target = resolve_py_module(resolved, index)
            if target:
                targets.add(target)
    return targets


TS_IMPORT_RE = re.compile(r"""(?:from\s*|import\s*)['"]([^'"]+)['"]""")
TS_SUFFIXES = ["", ".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.tsx"]


def resolve_ts(spec: str, base_dir: Path) -> str | None:
    if not spec.startswith("."):
        return None
    base = (base_dir / spec).resolve()
    for suffix in TS_SUFFIXES:
        candidate = Path(str(base) + suffix)
        if candidate.is_file():
            try:
                return candidate.relative_to(ROOT).as_posix()
            except ValueError:
                return None
    return None


def ts_edges(rel: Path, text: str) -> set[str]:
    targets: set[str] = set()
    for match in TS_IMPORT_RE.finditer(text):
        resolved = resolve_ts(match.group(1), (ROOT / rel).parent)
        if resolved:
            targets.add(resolved)
    return targets


def python_symbols(tree: ast.AST) -> list[str]:
    symbols: list[str] = []
    for node in getattr(tree, "body", []):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbols.append(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper():
                    symbols.append(target.id)
    return symbols[:30]


def collect_api_endpoints() -> list[dict]:
    endpoints: list[dict] = []
    api_dir = ROOT / "backend" / "app" / "api"
    for path in sorted(api_dir.glob("*.py")):
        if path.name == "__init__.py":
            continue
        text = path.read_text(encoding="utf-8")
        prefix_match = re.search(r"APIRouter\([^)]*prefix='([^']*)'", text)
        prefix = prefix_match.group(1) if prefix_match else ""
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if not (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and isinstance(decorator.func.value, ast.Name)
                    and decorator.func.value.id == "router"
                ):
                    continue
                if not decorator.args or not isinstance(decorator.args[0], ast.Constant):
                    continue
                sub_path = str(decorator.args[0].value)
                full = ("/api" + prefix + sub_path).replace("//", "/") or "/api"
                endpoints.append(
                    {
                        "method": decorator.func.attr.upper(),
                        "path": full,
                        "function": node.name,
                        "file": path.relative_to(ROOT).as_posix(),
                    }
                )
    return sorted(endpoints, key=lambda item: (item["path"], item["method"]))


def collect_tables() -> list[dict]:
    tables: list[dict] = []
    for path in sorted((ROOT / "backend" / "app" / "models").glob("*.py")):
        if path.name in {"__init__.py", "base.py"}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            table_name = None
            for stmt in node.body:
                if (
                    isinstance(stmt, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "__tablename__" for t in stmt.targets)
                    and isinstance(stmt.value, ast.Constant)
                ):
                    table_name = str(stmt.value.value)
            if not table_name:
                continue
            columns: list[str] = []
            foreign_keys: list[dict] = []
            for stmt in node.body:
                if not isinstance(stmt, ast.Assign):
                    continue
                targets = [t.id for t in stmt.targets if isinstance(t, ast.Name)]
                if not targets:
                    continue
                column = targets[0]
                columns.append(column)
                for child in ast.walk(stmt.value):
                    if (
                        isinstance(child, ast.Call)
                        and isinstance(child.func, ast.Name)
                        and child.func.id == "ForeignKey"
                        and child.args
                        and isinstance(child.args[0], ast.Constant)
                    ):
                        foreign_keys.append({"column": column, "references": str(child.args[0].value)})
            tables.append(
                {
                    "name": table_name,
                    "model": node.name,
                    "file": rel,
                    "columns": len(columns),
                    "foreign_keys": foreign_keys,
                }
            )
    return sorted(tables, key=lambda item: item["name"])


def collect_routes() -> list[dict]:
    app_file = ROOT / "frontend" / "src" / "App.tsx"
    text = app_file.read_text(encoding="utf-8")
    routes: list[dict] = []
    for match in re.finditer(r"<Route\s+index\s+element=\{<(\w+)\s*/>\}\s*/>", text):
        routes.append({"path": "/", "component": match.group(1)})
    for match in re.finditer(r'<Route\s+path="([^"]+)"\s+element=\{<(\w+)\s*/>\}\s*/>', text):
        path = match.group(1)
        if path == "*":
            continue
        full = "/" if path == "/" else "/" + path
        routes.append({"path": full, "component": match.group(2)})
    deduped = {(r["path"], r["component"]): r for r in routes}
    return sorted(deduped.values(), key=lambda item: item["path"])


def collect_jobs() -> list[dict]:
    scheduler_file = ROOT / "backend" / "app" / "jobs" / "scheduler.py"
    text = scheduler_file.read_text(encoding="utf-8")
    tree = ast.parse(text)
    jobs: list[dict] = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_job"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "scheduler"
        ):
            continue
        function = node.args[0].id if node.args and isinstance(node.args[0], ast.Name) else "?"
        keywords = {kw.arg: kw.value for kw in node.keywords}
        job_id = keyword_literal(keywords.get("id"))
        trigger = ast.get_source_segment(text, keywords.get("trigger")) if keywords.get("trigger") else ""
        jobs.append({"id": job_id, "function": function, "trigger": (trigger or "").strip()})
    return sorted(jobs, key=lambda item: str(item["id"]))


def keyword_literal(node: ast.AST | None):
    if isinstance(node, ast.Constant):
        return node.value
    return None


def collect_settings() -> dict[str, object]:
    config_file = ROOT / "backend" / "app" / "config.py"
    tree = ast.parse(config_file.read_text(encoding="utf-8"))
    settings: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Settings":
            for stmt in node.body:
                if not isinstance(stmt, ast.AnnAssign) or not isinstance(stmt.target, ast.Name):
                    continue
                try:
                    settings[stmt.target.id] = ast.literal_eval(stmt.value)
                except (ValueError, TypeError):
                    continue
    return settings


def project_version() -> str:
    text = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    match = re.search(r"version='([^']+)'", text)
    return match.group(1) if match else "unknown"


def build_graph() -> dict:
    files = list(iter_source_files())
    index = module_index(files)

    nodes: list[dict] = []
    edges: list[dict] = []
    for path, rel in files:
        posix = rel.as_posix()
        kind = kind_of(path)
        purpose = PURPOSE.get(posix, "")
        symbols: list[str] = []
        text = ""
        if kind == "python":
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
                tree = ast.parse(text)
                symbols = python_symbols(tree)
                if not purpose:
                    doc = ast.get_docstring(tree)
                    purpose = doc.strip().splitlines()[0] if doc else ""
            except (SyntaxError, OSError):
                tree = None
        else:
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                text = ""
            if not purpose and kind == "markdown":
                purpose = first_heading(path)

        node = {
            "id": posix,
            "layer": layer_of(rel),
            "kind": kind,
            "loc": line_count(path),
        }
        if purpose:
            node["purpose"] = purpose
        if symbols:
            node["symbols"] = symbols
        nodes.append(node)

        targets: set[str] = set()
        if kind == "python" and rel.as_posix().startswith("backend/"):
            try:
                targets |= python_edges(rel, ast.parse(text), index)
            except SyntaxError:
                pass
        elif kind in {"typescript", "javascript"}:
            targets |= ts_edges(rel, text)
        for target in sorted(targets):
            edges.append({"from": posix, "to": target, "type": "imports"})

    in_degree: dict[str, int] = {}
    for edge in edges:
        in_degree[edge["to"]] = in_degree.get(edge["to"], 0) + 1
    hotspots = [
        {"file": name, "imported_by": count}
        for name, count in sorted(in_degree.items(), key=lambda item: (-item[1], item[0]))[:12]
    ]

    stats = {
        "source_files": sum(1 for n in nodes if n["kind"] in {"python", "typescript", "javascript"}),
        "all_files": len(nodes),
        "edges": len(edges),
        "endpoints": len(collect_api_endpoints()),
        "tables": len(collect_tables()),
        "routes": len(collect_routes()),
        "jobs": len(collect_jobs()),
        "total_loc": sum(n["loc"] for n in nodes),
    }

    fingerprint_source = json.dumps(
        {"nodes": nodes, "edges": edges}, sort_keys=True, ensure_ascii=True
    ).encode("utf-8")

    return {
        "schema": "project-memory-graph/v1",
        "generator": "scripts/build_memory_graph.py",
        "project": {
            "name": "Indian Stock Market Simulator",
            "version": project_version(),
            "stack": "FastAPI + SQLAlchemy/SQLite + APScheduler + React 19/Vite/TypeScript/Tailwind",
            "domain": "NSE paper trading simulator (virtual money, real delayed quotes)",
            "money_unit": "integer paise (1 rupee = 100 paise) in DB and backend",
        },
        "entrypoints": ENTRYPOINTS,
        "stats": stats,
        "hotspots": hotspots,
        "endpoints": collect_api_endpoints(),
        "tables": collect_tables(),
        "routes": collect_routes(),
        "jobs": collect_jobs(),
        "settings": collect_settings(),
        "nodes": nodes,
        "edges": edges,
        "fingerprint": hashlib.sha256(fingerprint_source).hexdigest()[:16],
    }


def render_index(graph: dict) -> str:
    stats = graph["stats"]
    lines: list[str] = []
    add = lines.append

    add("# Generated Project Index")
    add("")
    add("> AUTO-GENERATED by `python scripts/build_memory_graph.py`. Do not edit by hand.")
    add("> Start with `AGENTS.md`; use this file for a one-shot overview.")
    add("")
    add(f"**{graph['project']['name']} v{graph['project']['version']}** - {graph['project']['domain']}")
    add("")
    add(f"Stack: {graph['project']['stack']}")
    add("")
    add(
        f"Stats: {stats['source_files']} source files, {stats['all_files']} tracked files, "
        f"{stats['edges']} import edges, {stats['endpoints']} endpoints, "
        f"{stats['tables']} tables, {stats['routes']} routes, {stats['jobs']} jobs, "
        f"{stats['total_loc']} LOC."
    )
    add("")

    add("## Entrypoints")
    add("")
    add("| File | Role |")
    add("|---|---|")
    for entry in graph["entrypoints"]:
        add(f"| `{entry['path']}` | {entry['role']} |")
    add("")

    add("## API endpoints (all under /api)")
    add("")
    add("| Method | Path | Handler | File |")
    add("|---|---|---|---|")
    for endpoint in graph["endpoints"]:
        add(
            f"| {endpoint['method']} | `{endpoint['path']}` | "
            f"`{endpoint['function']}` | `{endpoint['file']}` |"
        )
    add("")

    add("## Database tables")
    add("")
    add("| Table | Model | Cols | Key foreign keys | File |")
    add("|---|---|---|---|---|")
    for table in graph["tables"]:
        fks = ", ".join(f"{fk['column']}->{fk['references']}" for fk in table["foreign_keys"]) or "-"
        add(
            f"| `{table['name']}` | `{table['model']}` | {table['columns']} | {fks} | `{table['file']}` |"
        )
    add("")

    add("## Frontend routes")
    add("")
    add("| Path | Component |")
    add("|---|---|")
    for route in graph["routes"]:
        add(f"| `{route['path']}` | `{route['component']}` |")
    add("")

    add("## Scheduled jobs (IST)")
    add("")
    add("| Job id | Function | Trigger |")
    add("|---|---|---|")
    for job in graph["jobs"]:
        add(f"| `{job['id']}` | `{job['function']}` | `{job['trigger']}` |")
    add("")

    add("## Key settings (defaults)")
    add("")
    add("| Setting | Default |")
    add("|---|---|")
    for key, value in graph["settings"].items():
        add(f"| `{key}` | `{value}` |")
    add("")

    add("## Most-imported files (best starting points)")
    add("")
    add("| File | Imported by |")
    add("|---|---|")
    for hotspot in graph["hotspots"]:
        add(f"| `{hotspot['file']}` | {hotspot['imported_by']} |")
    add("")

    add("## Source inventory")
    add("")
    add("| File | LOC | Purpose |")
    add("|---|---|---|")
    for node in graph["nodes"]:
        if node["kind"] not in {"python", "typescript", "javascript"}:
            continue
        purpose = node.get("purpose", "")
        add(f"| `{node['id']}` | {node['loc']} | {purpose} |")
    add("")

    add("## Reading order for agents")
    add("")
    for name, role in [
        ("AGENTS.md", "entrypoint and non-negotiables"),
        ("docs/memory-graph/01-system.md", "architecture and runtime flow"),
        ("docs/memory-graph/02-backend.md", "backend module map"),
        ("docs/memory-graph/03-data-model.md", "tables and invariants"),
        ("docs/memory-graph/04-api.md", "API contract"),
        ("docs/memory-graph/05-frontend.md", "UI routes and state"),
        ("docs/memory-graph/06-runtime-rules.md", "market/order/AI runtime rules"),
        ("docs/memory-graph/07-ai.md", "AI trader, debate, knowledge graph"),
        ("docs/memory-graph/08-ops.md", "run/build/test/deploy"),
        ("docs/memory-graph/09-conventions.md", "conventions and gotchas"),
        ("docs/memory-graph/10-change-map.md", "where to edit for a task"),
    ]:
        add(f"- `{name}` - {role}")
    add("")
    return "\n".join(lines)


def write_text_lf(path: Path, text: str) -> None:
    """Write UTF-8 with LF endings so output is identical on every OS."""
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def write_outputs(graph: dict) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    write_text_lf(GRAPH_FILE, json.dumps(graph, indent=2, ensure_ascii=True) + "\n")
    write_text_lf(INDEX_FILE, render_index(graph) + "\n")


def main(argv: list[str]) -> int:
    check = "--check" in argv
    graph = build_graph()
    graph_text = json.dumps(graph, indent=2, ensure_ascii=True) + "\n"
    index_text = render_index(graph) + "\n"

    if check:
        stale = []
        for path, expected in ((GRAPH_FILE, graph_text), (INDEX_FILE, index_text)):
            actual = path.read_text(encoding="utf-8") if path.exists() else ""
            if actual != expected:
                stale.append(path.relative_to(ROOT).as_posix())
        if stale:
            print("Memory graph is stale: " + ", ".join(stale))
            print("Run: python scripts/build_memory_graph.py")
            return 1
        print("Memory graph is up to date.")
        return 0

    write_outputs(graph)
    print(f"Wrote {GRAPH_FILE.relative_to(ROOT)}")
    print(f"Wrote {INDEX_FILE.relative_to(ROOT)}")
    print(
        f"fingerprint={graph['fingerprint']} nodes={len(graph['nodes'])} "
        f"edges={len(graph['edges'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
