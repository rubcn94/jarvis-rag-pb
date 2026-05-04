"""JARVIS observability — Phase 6.

Langfuse tracing (optional, graceful no-op) + in-memory/SQLite metrics.
"""
from jarvis.observability.metrics import MetricsCollector, QueryMetrics, get_collector
from jarvis.observability.tracing import (
    ObservabilityConfig,
    get_tracer,
    is_enabled,
    observe_node,
)

__all__ = [
    "ObservabilityConfig",
    "get_tracer",
    "is_enabled",
    "observe_node",
    "MetricsCollector",
    "QueryMetrics",
    "get_collector",
]
