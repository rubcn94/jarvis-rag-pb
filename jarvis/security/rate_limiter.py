"""Per-tool token-bucket rate limiter — Phase 7.

Prevents runaway agent loops from burning API quota or hammering local resources.

Usage::

    limiter = RateLimiter()
    limiter.configure("web_search", max_calls=10, window_s=60)
    limiter.configure("read_file",  max_calls=100, window_s=60)

    if limiter.check("web_search"):
        # proceed
    else:
        raise RateLimitExceeded("web_search", ...)
"""
from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


class RateLimitExceeded(Exception):
    """Raised when a tool exceeds its configured rate limit."""

    def __init__(self, tool_name: str, limit: int, window_s: float):
        self.tool_name = tool_name
        self.limit = limit
        self.window_s = window_s
        super().__init__(
            f"Rate limit exceeded for '{tool_name}': "
            f"max {limit} calls per {window_s}s"
        )


@dataclass
class _BucketConfig:
    max_calls: int
    window_s: float


@dataclass
class _Bucket:
    config: _BucketConfig
    calls: deque[float] = field(default_factory=deque)

    def _prune(self, now: float) -> None:
        cutoff = now - self.config.window_s
        while self.calls and self.calls[0] < cutoff:
            self.calls.popleft()

    def is_allowed(self, now: float | None = None) -> bool:
        now = now or time.monotonic()
        self._prune(now)
        return len(self.calls) < self.config.max_calls

    def record(self, now: float | None = None) -> None:
        self.calls.append(now or time.monotonic())

    def remaining(self, now: float | None = None) -> int:
        now = now or time.monotonic()
        self._prune(now)
        return max(0, self.config.max_calls - len(self.calls))

    def reset_at(self, now: float | None = None) -> float:
        """Timestamp when the oldest call leaves the window."""
        now = now or time.monotonic()
        self._prune(now)
        if not self.calls:
            return now
        return self.calls[0] + self.config.window_s


# Default limits applied to every unconfigured tool
_DEFAULT_CONFIG = _BucketConfig(max_calls=60, window_s=60.0)


class RateLimiter:
    """Sliding-window rate limiter keyed by tool name.

    Args:
        default_max_calls: Calls allowed per window for unconfigured tools.
        default_window_s:  Window size in seconds for unconfigured tools.
    """

    def __init__(
        self,
        default_max_calls: int = 60,
        default_window_s: float = 60.0,
    ):
        self._default = _BucketConfig(default_max_calls, default_window_s)
        self._configs: dict[str, _BucketConfig] = {}
        self._buckets: dict[str, _Bucket] = {}

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def configure(self, tool_name: str, max_calls: int, window_s: float = 60.0) -> None:
        """Set rate limit for a specific tool.

        Args:
            tool_name: Tool identifier.
            max_calls: Maximum number of calls allowed in the window.
            window_s:  Sliding window duration in seconds.
        """
        self._configs[tool_name] = _BucketConfig(max_calls, window_s)
        # Drop existing bucket so it's rebuilt with new config
        self._buckets.pop(tool_name, None)
        logger.debug("Rate limit set: %s → %d/%gs", tool_name, max_calls, window_s)

    def configure_many(self, limits: dict[str, Any]) -> None:
        """Bulk-configure from a dict like {"web_search": {"max_calls": 10, "window_s": 60}}."""
        for name, cfg in limits.items():
            if isinstance(cfg, dict):
                self.configure(name, cfg["max_calls"], cfg.get("window_s", 60.0))
            elif isinstance(cfg, (int, float)):
                self.configure(name, int(cfg))

    # ------------------------------------------------------------------
    # Checking / recording
    # ------------------------------------------------------------------

    def _get_bucket(self, tool_name: str) -> _Bucket:
        if tool_name not in self._buckets:
            cfg = self._configs.get(tool_name, self._default)
            self._buckets[tool_name] = _Bucket(config=cfg)
        return self._buckets[tool_name]

    def check(self, tool_name: str) -> bool:
        """Return True if a call is allowed RIGHT NOW (does not record the call)."""
        return self._get_bucket(tool_name).is_allowed()

    def record(self, tool_name: str) -> None:
        """Record that a call happened (call after the tool executes)."""
        self._get_bucket(tool_name).record()

    def acquire(self, tool_name: str) -> None:
        """Check and record atomically.  Raises RateLimitExceeded if over limit."""
        bucket = self._get_bucket(tool_name)
        if not bucket.is_allowed():
            raise RateLimitExceeded(
                tool_name,
                bucket.config.max_calls,
                bucket.config.window_s,
            )
        bucket.record()

    def remaining(self, tool_name: str) -> int:
        """Return remaining calls allowed in the current window."""
        return self._get_bucket(tool_name).remaining()

    def reset_at(self, tool_name: str) -> float:
        """Return the monotonic timestamp when the oldest call leaves the window."""
        return self._get_bucket(tool_name).reset_at()

    def status(self) -> dict[str, Any]:
        """Return a snapshot of all active buckets."""
        now = time.monotonic()
        return {
            name: {
                "remaining": bucket.remaining(now),
                "max_calls": bucket.config.max_calls,
                "window_s": bucket.config.window_s,
            }
            for name, bucket in self._buckets.items()
        }

    def reset(self, tool_name: str | None = None) -> None:
        """Clear call history for one or all tools."""
        if tool_name:
            self._buckets.pop(tool_name, None)
        else:
            self._buckets.clear()


# ---------------------------------------------------------------------------
# Process-level singleton
# ---------------------------------------------------------------------------

_global_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    """Return the process-level RateLimiter singleton."""
    global _global_limiter
    if _global_limiter is None:
        _global_limiter = RateLimiter()
        # Sensible defaults for known expensive tools
        _global_limiter.configure("web_search", max_calls=20, window_s=60)
        _global_limiter.configure("web_browse", max_calls=10, window_s=60)
        _global_limiter.configure("run_code",   max_calls=10, window_s=60)
        _global_limiter.configure("llm_call",   max_calls=60, window_s=60)
    return _global_limiter


def reset_rate_limiter() -> None:
    global _global_limiter
    _global_limiter = None
