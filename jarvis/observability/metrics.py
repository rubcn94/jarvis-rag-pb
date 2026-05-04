"""In-memory + SQLite metrics collector — Phase 6.

Usage::

    from jarvis.observability.metrics import get_collector, QueryMetrics

    collector = get_collector()
    collector.record(QueryMetrics(
        query="what is AI?",
        route="rag",
        latency_ms=340.0,
        input_tokens=120,
        output_tokens=80,
    ))
    print(collector.summary())
"""
from __future__ import annotations

import logging
import os
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class QueryMetrics:
    query: str
    route: str | None
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    success: bool = True
    error: str | None = None
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


class MetricsCollector:
    """Circular in-memory buffer with optional SQLite persistence.

    Args:
        buffer_size: Maximum number of recent metrics to keep in RAM.
        db_path: Path to SQLite DB for persistence. None = memory only.
    """

    def __init__(self, buffer_size: int = 1000, db_path: str | None = None):
        self._buffer: deque[QueryMetrics] = deque(maxlen=buffer_size)
        self._db_path = db_path
        if db_path:
            self._init_db()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _init_db(self) -> None:
        import sqlite3
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS query_metrics (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp       REAL    NOT NULL,
                    query           TEXT,
                    route           TEXT,
                    latency_ms      REAL,
                    input_tokens    INTEGER DEFAULT 0,
                    output_tokens   INTEGER DEFAULT 0,
                    success         INTEGER DEFAULT 1,
                    error           TEXT
                )
            """)
            conn.commit()

    def _persist(self, m: QueryMetrics) -> None:
        if not self._db_path:
            return
        try:
            import sqlite3
            with sqlite3.connect(self._db_path) as conn:
                conn.execute(
                    "INSERT INTO query_metrics "
                    "(timestamp,query,route,latency_ms,input_tokens,output_tokens,success,error) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (m.timestamp, m.query, m.route, m.latency_ms,
                     m.input_tokens, m.output_tokens, int(m.success), m.error),
                )
                conn.commit()
        except Exception as exc:
            logger.debug("Metrics persistence failed: %s", exc)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def record(self, m: QueryMetrics) -> None:
        """Record a single query metric."""
        self._buffer.append(m)
        self._persist(m)

    def recent(self, n: int = 100) -> list[QueryMetrics]:
        """Return the *n* most recent metrics."""
        items = list(self._buffer)
        return items[-n:]

    def summary(self) -> dict[str, Any]:
        """Return aggregated stats over all buffered metrics."""
        items = list(self._buffer)
        if not items:
            return {"total": 0}

        n = len(items)
        latencies = sorted(m.latency_ms for m in items)
        successes = sum(1 for m in items if m.success)

        def _percentile(sorted_list: list[float], p: float) -> float:
            idx = max(0, int(len(sorted_list) * p) - 1)
            return round(sorted_list[idx], 2)

        route_counts: dict[str, int] = {}
        for m in items:
            key = m.route or "unknown"
            route_counts[key] = route_counts.get(key, 0) + 1

        return {
            "total": n,
            "success_rate": round(successes / n, 4),
            "p50_ms": _percentile(latencies, 0.50),
            "p95_ms": _percentile(latencies, 0.95),
            "p99_ms": _percentile(latencies, 0.99),
            "avg_latency_ms": round(sum(latencies) / n, 2),
            "avg_input_tokens": round(sum(m.input_tokens for m in items) / n, 1),
            "avg_output_tokens": round(sum(m.output_tokens for m in items) / n, 1),
            "routes": route_counts,
        }

    def clear(self) -> None:
        """Clear the in-memory buffer (does not delete persisted rows)."""
        self._buffer.clear()


# ---------------------------------------------------------------------------
# Global singleton
# ---------------------------------------------------------------------------

_global_collector: MetricsCollector | None = None


def get_collector() -> MetricsCollector:
    """Return the process-level MetricsCollector singleton."""
    global _global_collector
    if _global_collector is None:
        db = os.getenv("JARVIS_METRICS_DB", "")
        _global_collector = MetricsCollector(db_path=db or None)
    return _global_collector


def reset_collector() -> None:
    """Reset the singleton — useful for tests."""
    global _global_collector
    _global_collector = None
