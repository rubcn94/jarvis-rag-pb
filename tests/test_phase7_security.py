"""Tests for Phase 7 — security hardening (immutable audit log, rate limiter, sandbox)."""
from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# ImmutableAuditLog — hash chain
# ---------------------------------------------------------------------------

class TestImmutableAuditLog:
    def test_append_returns_entry(self):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        entry = log.append("TEST_EVENT", {"key": "value"}, user="alice")
        assert entry.event == "TEST_EVENT"
        assert entry.data == {"key": "value"}
        assert entry.user == "alice"
        assert len(entry.entry_hash) == 64

    def test_first_entry_uses_genesis_hash(self):
        from jarvis.security.immutable_audit import _GENESIS_HASH, ImmutableAuditLog
        log = ImmutableAuditLog()
        entry = log.append("FIRST")
        assert entry.prev_hash == _GENESIS_HASH

    def test_second_entry_links_to_first(self):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        e1 = log.append("FIRST")
        e2 = log.append("SECOND")
        assert e2.prev_hash == e1.entry_hash

    def test_verify_chain_passes_for_intact_log(self):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        for i in range(5):
            log.append(f"EVENT_{i}", {"i": i})
        ok, errors = log.verify_chain()
        assert ok is True
        assert errors == []

    def test_verify_chain_empty_log(self):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        ok, errors = log.verify_chain()
        assert ok is True

    def test_tamper_detection(self, tmp_path):
        import sqlite3

        from jarvis.security.immutable_audit import ImmutableAuditLog
        db = str(tmp_path / "audit.db")
        log = ImmutableAuditLog(db)
        log.append("FIRST", {"a": 1})
        log.append("SECOND", {"b": 2})
        log.append("THIRD", {"c": 3})

        # Tamper: change the data of entry 1 directly in the DB
        conn = sqlite3.connect(db)
        conn.execute("UPDATE audit_chain SET data='{\"a\": 999}' WHERE id=1")
        conn.commit()
        conn.close()

        ok, errors = log.verify_chain()
        assert ok is False
        assert len(errors) >= 1

    def test_recent_newest_first(self):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        for i in range(5):
            log.append(f"EVENT_{i}")
        recent = log.recent(3)
        assert len(recent) == 3
        assert recent[0].id > recent[1].id  # newest first

    def test_count(self):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        assert log.count() == 0
        log.append("A")
        log.append("B")
        assert log.count() == 2

    def test_export_json(self, tmp_path):
        import json

        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        log.append("EXPORT_TEST", {"x": 1})
        out = tmp_path / "export.json"
        log.export_json(out)
        data = json.loads(out.read_text())
        assert len(data) == 1
        assert data[0]["event"] == "EXPORT_TEST"

    def test_sqlite_persistence(self, tmp_path):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        db = str(tmp_path / "persist.db")
        log1 = ImmutableAuditLog(db)
        log1.append("WRITE_ME")
        # Open a second instance pointing to same DB
        log2 = ImmutableAuditLog(db)
        assert log2.count() == 1
        ok, errors = log2.verify_chain()
        assert ok is True

    def test_entry_hash_is_valid(self):
        from jarvis.security.immutable_audit import ImmutableAuditLog
        log = ImmutableAuditLog()
        entry = log.append("VALIDATE")
        assert entry.is_valid() is True

    def test_entry_canonical_json_is_deterministic(self):
        from jarvis.security.immutable_audit import AuditEntry
        e = AuditEntry(
            id=1,
            timestamp=1000.0,
            event="TEST",
            data={"b": 2, "a": 1},
            user="bob",
            prev_hash="abc",
            entry_hash="",
        )
        j1 = e.canonical_json()
        j2 = e.canonical_json()
        assert j1 == j2
        # Keys must be sorted
        assert j1.index('"a"') < j1.index('"b"')


# ---------------------------------------------------------------------------
# RateLimiter
# ---------------------------------------------------------------------------

class TestRateLimiter:
    def test_allows_under_limit(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter(default_max_calls=5, default_window_s=60)
        for _ in range(5):
            rl.acquire("my_tool")  # should not raise

    def test_raises_over_limit(self):
        from jarvis.security.rate_limiter import RateLimiter, RateLimitExceeded
        rl = RateLimiter(default_max_calls=3, default_window_s=60)
        for _ in range(3):
            rl.acquire("my_tool")
        with pytest.raises(RateLimitExceeded) as exc_info:
            rl.acquire("my_tool")
        assert exc_info.value.tool_name == "my_tool"

    def test_configure_overrides_default(self):
        from jarvis.security.rate_limiter import RateLimiter, RateLimitExceeded
        rl = RateLimiter(default_max_calls=100)
        rl.configure("restricted", max_calls=2, window_s=60)
        rl.acquire("restricted")
        rl.acquire("restricted")
        with pytest.raises(RateLimitExceeded):
            rl.acquire("restricted")

    def test_remaining_decrements(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter(default_max_calls=5, default_window_s=60)
        assert rl.remaining("tool_a") == 5
        rl.record("tool_a")
        assert rl.remaining("tool_a") == 4

    def test_window_expiry(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter(default_max_calls=2, default_window_s=0.1)  # 100ms window
        rl.acquire("fast_tool")
        rl.acquire("fast_tool")
        # Now over limit
        assert rl.check("fast_tool") is False
        # Wait for window to expire
        time.sleep(0.15)
        # Should be allowed again
        assert rl.check("fast_tool") is True

    def test_check_does_not_record(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter(default_max_calls=3, default_window_s=60)
        for _ in range(10):
            rl.check("observer")  # check never records
        assert rl.remaining("observer") == 3

    def test_reset_clears_bucket(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter(default_max_calls=2, default_window_s=60)
        rl.acquire("tool_x")
        rl.acquire("tool_x")
        rl.reset("tool_x")
        assert rl.remaining("tool_x") == 2

    def test_reset_all(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter(default_max_calls=2, default_window_s=60)
        rl.acquire("tool_a")
        rl.acquire("tool_b")
        rl.reset()
        assert rl.remaining("tool_a") == 2
        assert rl.remaining("tool_b") == 2

    def test_status_snapshot(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter(default_max_calls=10, default_window_s=60)
        rl.acquire("tool_snap")
        s = rl.status()
        assert "tool_snap" in s
        assert s["tool_snap"]["remaining"] == 9

    def test_configure_many(self):
        from jarvis.security.rate_limiter import RateLimiter
        rl = RateLimiter()
        rl.configure_many({
            "web_search": {"max_calls": 5, "window_s": 30},
            "read_file": {"max_calls": 100},
        })
        assert rl.remaining("web_search") == 5
        assert rl.remaining("read_file") == 100

    def test_rate_limit_exceeded_message(self):
        from jarvis.security.rate_limiter import RateLimitExceeded
        exc = RateLimitExceeded("web_search", 10, 60.0)
        assert "web_search" in str(exc)
        assert "10" in str(exc)

    def test_global_singleton(self):
        from jarvis.security.rate_limiter import get_rate_limiter, reset_rate_limiter
        reset_rate_limiter()
        r1 = get_rate_limiter()
        r2 = get_rate_limiter()
        assert r1 is r2
        reset_rate_limiter()

    def test_global_has_default_tool_limits(self):
        from jarvis.security.rate_limiter import get_rate_limiter, reset_rate_limiter
        reset_rate_limiter()
        rl = get_rate_limiter()
        # web_search should have a lower limit than default
        assert rl.remaining("web_search") <= 20
        reset_rate_limiter()


# ---------------------------------------------------------------------------
# Sandbox
# ---------------------------------------------------------------------------

class TestSandbox:
    def test_run_code_hello_world(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=False)
        result = s.run_code("print('hello sandbox')")
        assert result.success is True
        assert "hello sandbox" in result.stdout

    def test_run_code_arithmetic(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=False)
        result = s.run_code("print(2 + 2)")
        assert "4" in result.stdout

    def test_run_code_timeout(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(timeout=0.5, use_firejail=False)
        result = s.run_code("import time; time.sleep(5)")
        assert result.timed_out is True
        assert result.exit_code == 124

    def test_run_code_syntax_error(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=False)
        result = s.run_code("def bad(")
        assert result.success is False
        assert result.exit_code != 0

    def test_unsupported_language(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=False)
        result = s.run_code("puts 'hello'", language="ruby")
        assert result.success is False
        assert "not supported" in result.stderr

    def test_run_command_echo(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=False)
        result = s.run_command(["echo", "test output"])
        assert result.success is True
        assert "test output" in result.stdout

    def test_run_command_timeout(self):
        import sys

        from jarvis.security.sandbox import Sandbox
        s = Sandbox(timeout=0.5, use_firejail=False)
        result = s.run_command([sys.executable, "-c", "import time; time.sleep(5)"])
        assert result.timed_out is True

    def test_duration_recorded(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=False)
        result = s.run_code("pass")
        assert result.duration_s >= 0.0

    def test_backend_without_firejail(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=False)
        assert s.backend == "subprocess"

    def test_backend_with_firejail(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(use_firejail=True)
        assert s.backend == "firejail"

    def test_global_singleton(self):
        from jarvis.security.sandbox import get_sandbox, reset_sandbox
        reset_sandbox()
        s1 = get_sandbox()
        s2 = get_sandbox()
        assert s1 is s2
        reset_sandbox()

    def test_max_output_truncated(self):
        from jarvis.security.sandbox import Sandbox
        s = Sandbox(max_output=10, use_firejail=False)
        result = s.run_code("print('A' * 1000)")
        assert len(result.stdout) <= 10


# ---------------------------------------------------------------------------
# API rate limiting (middleware)
# ---------------------------------------------------------------------------

class TestAPIRateLimitMiddleware:
    def test_rate_limit_disabled_by_default(self):
        from unittest.mock import patch

        from fastapi.testclient import TestClient

        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("api.main._RATE_LIMIT", 0):
            from api.main import app
            with TestClient(app) as c:
                for _ in range(5):
                    resp = c.get("/health")
                    assert resp.status_code == 200

    def test_rate_limit_enforced(self):
        from fastapi.testclient import TestClient

        import api.main as main_mod

        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_RATE_LIMIT", 2):
            # Reset rate windows
            main_mod._rate_windows.clear()
            with TestClient(main_mod.app, raise_server_exceptions=False) as c:
                r1 = c.get("/health")
                r2 = c.get("/health")
                r3 = c.get("/health")
            main_mod._rate_windows.clear()

        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 429

    def test_rate_limit_retry_after_header(self):
        from fastapi.testclient import TestClient

        import api.main as main_mod

        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_RATE_LIMIT", 1):
            main_mod._rate_windows.clear()
            with TestClient(main_mod.app, raise_server_exceptions=False) as c:
                c.get("/health")
                resp = c.get("/health")
            main_mod._rate_windows.clear()

        assert resp.status_code == 429
        assert "retry-after" in resp.headers


# ---------------------------------------------------------------------------
# Security module __init__ exports
# ---------------------------------------------------------------------------

class TestSecurityModuleExports:
    def test_immutable_audit_exported(self):
        from jarvis.security import AuditEntry, ImmutableAuditLog
        assert ImmutableAuditLog is not None
        assert AuditEntry is not None

    def test_rate_limiter_exported(self):
        from jarvis.security import RateLimiter, RateLimitExceeded
        assert RateLimiter is not None
        assert RateLimitExceeded is not None

    def test_sandbox_exported(self):
        from jarvis.security import Sandbox, SandboxResult
        assert Sandbox is not None
        assert SandboxResult is not None
