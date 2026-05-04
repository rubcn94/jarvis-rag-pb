"""Langfuse tracing integration — Phase 6.

Graceful no-op when LANGFUSE_HOST / keys are not set or langfuse not installed.

Usage::

    from jarvis.observability.tracing import observe_node, get_tracer

    @observe_node("rag")
    async def rag_node(state):
        ...

    # Manual trace
    tracer = get_tracer()
    trace = tracer.trace(name="my-op", input={"q": query})
    trace.span(name="llm-call", output=response).end()
    tracer.flush()
"""
from __future__ import annotations

import asyncio
import functools
import logging
import os
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)

_AVAILABLE = False
try:
    import langfuse as _langfuse_mod  # noqa: F401
    _AVAILABLE = True
except ImportError:
    pass


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

@dataclass
class ObservabilityConfig:
    host: str = ""
    public_key: str = ""
    secret_key: str = ""
    enabled: bool = False

    @classmethod
    def from_env(cls) -> ObservabilityConfig:
        host = os.getenv("LANGFUSE_HOST", "")
        pub = os.getenv("LANGFUSE_PUBLIC_KEY", "")
        sec = os.getenv("LANGFUSE_SECRET_KEY", "")
        enabled = bool(host and pub and sec and _AVAILABLE)
        return cls(host=host, public_key=pub, secret_key=sec, enabled=enabled)


# ---------------------------------------------------------------------------
# No-op stubs
# ---------------------------------------------------------------------------

class _NoOpSpan:
    """Zero-cost span when tracing is disabled."""

    def span(self, *args, **kwargs) -> _NoOpSpan:
        return self

    def generation(self, **kwargs) -> _NoOpSpan:
        return self

    def event(self, **kwargs) -> _NoOpSpan:
        return self

    def score(self, **kwargs) -> _NoOpSpan:
        return self

    def end(self, **kwargs) -> _NoOpSpan:
        return self

    def update(self, **kwargs) -> _NoOpSpan:
        return self

    def __enter__(self) -> _NoOpSpan:
        return self

    def __exit__(self, *args) -> None:
        pass


class _NoOpTracer:
    """Tracer that does nothing — used when Langfuse is not configured."""

    def trace(self, name: str = "", **kwargs) -> _NoOpSpan:
        return _NoOpSpan()

    def flush(self) -> None:
        pass

    def shutdown(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Singleton tracer
# ---------------------------------------------------------------------------

_tracer_instance = None


def get_tracer():
    """Return the Langfuse client or a no-op tracer (singleton)."""
    global _tracer_instance
    if _tracer_instance is None:
        cfg = ObservabilityConfig.from_env()
        if cfg.enabled:
            try:
                from langfuse import Langfuse
                _tracer_instance = Langfuse(
                    public_key=cfg.public_key,
                    secret_key=cfg.secret_key,
                    host=cfg.host,
                )
                logger.info("Langfuse tracing enabled at %s", cfg.host)
            except Exception as exc:
                logger.warning("Langfuse init failed (%s) — no-op tracer active", exc)
                _tracer_instance = _NoOpTracer()
        else:
            _tracer_instance = _NoOpTracer()
    return _tracer_instance


def reset_tracer() -> None:
    """Reset the singleton — useful for tests."""
    global _tracer_instance
    _tracer_instance = None


def is_enabled() -> bool:
    """Return True if Langfuse is configured and available."""
    return ObservabilityConfig.from_env().enabled


# ---------------------------------------------------------------------------
# @observe_node decorator
# ---------------------------------------------------------------------------

def observe_node(name: str):
    """Decorator that wraps a LangGraph node function with a Langfuse span.

    Works with both sync and async functions. No-op when tracing disabled.

    Args:
        name: Human-readable name for the node (used as span name).
    """

    def decorator(fn):
        if asyncio.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(state, *args, **kwargs):
                tracer = get_tracer()
                trace = tracer.trace(name=f"node:{name}", input=_safe_dict(state))
                t0 = time.monotonic()
                try:
                    result = await fn(state, *args, **kwargs)
                    trace.span(
                        name=name,
                        input=_safe_dict(state),
                        output=_safe_dict(result),
                        metadata={"latency_ms": round((time.monotonic() - t0) * 1000, 2)},
                    ).end()
                    return result
                except Exception as exc:
                    trace.span(
                        name=name,
                        level="ERROR",
                        status_message=str(exc),
                        metadata={"latency_ms": round((time.monotonic() - t0) * 1000, 2)},
                    ).end()
                    raise
            return async_wrapper
        else:
            @functools.wraps(fn)
            def sync_wrapper(state, *args, **kwargs):
                tracer = get_tracer()
                trace = tracer.trace(name=f"node:{name}", input=_safe_dict(state))
                t0 = time.monotonic()
                try:
                    result = fn(state, *args, **kwargs)
                    trace.span(
                        name=name,
                        input=_safe_dict(state),
                        output=_safe_dict(result),
                        metadata={"latency_ms": round((time.monotonic() - t0) * 1000, 2)},
                    ).end()
                    return result
                except Exception as exc:
                    trace.span(
                        name=name,
                        level="ERROR",
                        status_message=str(exc),
                        metadata={"latency_ms": round((time.monotonic() - t0) * 1000, 2)},
                    ).end()
                    raise
            return sync_wrapper

    return decorator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_dict(obj) -> dict:
    """Convert a state-like object to a plain dict, skipping non-serialisable values."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            try:
                if isinstance(v, (str, int, float, bool, list, type(None))):
                    out[k] = v
                else:
                    out[k] = str(v)
            except Exception:
                out[k] = "<unserializable>"
        return out
    return {}
