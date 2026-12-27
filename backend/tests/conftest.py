"""Shared test bootstrap.

Guarantees tests never touch the real database and never start the background
scheduler or the network quote refresh. The app reads these variables at import
time, so they must be set before any ``app.*`` module is imported (pytest loads
conftest.py before collecting test modules).
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

_TMP_DIR = Path(tempfile.gettempdir()) / "opencode_stock_sim_tests"
_TMP_DIR.mkdir(parents=True, exist_ok=True)
_DB_PATH = _TMP_DIR / f"test_sim_{os.getpid()}.db"
for suffix in ("", "-wal", "-shm"):
    try:
        Path(str(_DB_PATH) + suffix).unlink()
    except FileNotFoundError:
        pass

os.environ["DATABASE_URL"] = f"sqlite:///{_DB_PATH.as_posix()}"
os.environ["TESTING"] = "1"
os.environ.setdefault("ALLOW_ANONYMOUS", "true")
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production")
