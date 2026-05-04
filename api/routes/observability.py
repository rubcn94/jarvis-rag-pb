"""Observability endpoints: /metrics and /tracing/status."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/observability", tags=["observability"])


@router.get("/metrics")
async def get_metrics():
    """Return aggregated query metrics (latency percentiles, token counts, routes)."""
    from jarvis.observability.metrics import get_collector
    collector = get_collector()
    return {
        "summary": collector.summary(),
        "recent": [
            {
                "query": m.query[:100],
                "route": m.route,
                "latency_ms": round(m.latency_ms, 2),
                "success": m.success,
                "timestamp": m.timestamp,
            }
            for m in collector.recent(20)
        ],
    }


@router.get("/tracing/status")
async def tracing_status():
    """Return Langfuse tracing configuration status."""
    from jarvis.observability.tracing import _AVAILABLE, ObservabilityConfig
    cfg = ObservabilityConfig.from_env()
    return {
        "langfuse_installed": _AVAILABLE,
        "enabled": cfg.enabled,
        "host": cfg.host if cfg.enabled else None,
    }
