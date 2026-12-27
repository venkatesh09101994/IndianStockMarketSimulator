"""Process-wide serialization for money-mutating operations.

SQLite allows a single writer, and the FastAPI thread pool and APScheduler
threads run concurrently inside the same process. Taking this lock across
place/cancel/expire/fill keeps read-modify-write sequences (cash checks,
blocked amounts, order status) atomic and prevents lost updates or a
double release between e.g. a cancelling request and the order engine.

It is an RLock because ``place_order`` calls ``execute_order`` and jobs call
service functions that may acquire it again.
"""
import functools
import threading

TRADING_LOCK = threading.RLock()


def synchronized(fn):
    """Run ``fn`` while holding the process-wide trading lock."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with TRADING_LOCK:
            return fn(*args, **kwargs)

    return wrapper
