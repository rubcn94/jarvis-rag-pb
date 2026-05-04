"""Tests for Phase 6 — observability (tracing + metrics)."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# ObservabilityConfig
# ---------------------------------------------------------------------------

class TestObservabilityConfig:
    def test_disabled_when_env_not_set(self):
        from jarvis.observability.tracing import ObservabilityConfig
        with patch.dict("os.environ", {}, clear=False):
            # Remove any LANGFUSE vars
            import os
            for key in ("LANGFUSE_HOST", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
                os.environ.pop(key, None)
            cfg = ObservabilityConfig.from_env()
        assert cfg.enabled is False

    def test_enabled_when_all_env_set(self):
        from jarvis.observability.tracing import _AVAILABLE, ObservabilityConfig
        env = {
            "LANGFUSE_HOST": "http://localhost:3000",
            "LANGFUSE_PUBLIC_KEY": "pk-test",
            "LANGFUSE_SECRET_KEY": "sk-test",
        }
        with patch.dict("os.environ", env):
            cfg = ObservabilityConfig.from_env()
        # enabled only if langfuse package is also installed
        assert cfg.enabled == (_AVAILABLE and True)
        assert cfg.host == "http://localhost:3000"

    def test_disabled_if_partial_env(self):
        from jarvis.observability.tracing import ObservabilityConfig
        env = {"LANGFUSE_HOST": "http://localhost:3000"}
        with patch.dict("os.environ", env):
            cfg = ObservabilityConfig.from_env()
        assert cfg.enabled is False


# ---------------------------------------------------------------------------
# NoOpTracer / _NoOpSpan
# ---------------------------------------------------------------------------

class TestNoOpTracer:
    def test_trace_returns_span(self):
        from jarvis.observability.tracing import _NoOpTracer
        tracer = _NoOpTracer()
        span = tracer.trace(name="test", input={"q": "hello"})
        assert span is not None

    def test_span_chaining(self):
        from jarvis.observability.tracing import _NoOpSpan
        span = _NoOpSpan()
        assert span.span(name="sub") is span
        assert span.generation() is span
        assert span.event() is span
        assert span.score() is span
        assert span.end() is span
        assert span.update() is span

    def test_span_context_manager(self):
        from jarvis.observability.tracing import _NoOpSpan
        with _NoOpSpan() as s:
            assert s is not None

    def test_flush_noop(self):
        from jarvis.observability.tracing import _NoOpTracer
        tracer = _NoOpTracer()
        tracer.flush()  # should not raise

    def test_shutdown_noop(self):
        from jarvis.observability.tracing import _NoOpTracer
        tracer = _NoOpTracer()
        tracer.shutdown()  # should not raise


# ---------------------------------------------------------------------------
# get_tracer singleton
# ---------------------------------------------------------------------------

class TestGetTracer:
    def test_returns_noop_when_disabled(self):
        from jarvis.observability.tracing import _NoOpTracer, get_tracer, reset_tracer
        reset_tracer()
        import os
        for key in ("LANGFUSE_HOST", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
            os.environ.pop(key, None)
        tracer = get_tracer()
        assert isinstance(tracer, _NoOpTracer)
        reset_tracer()

    def test_singleton_same_object(self):
        from jarvis.observability.tracing import get_tracer, reset_tracer
        reset_tracer()
        t1 = get_tracer()
        t2 = get_tracer()
        assert t1 is t2
        reset_tracer()

    def test_is_enabled_false_when_no_env(self):
        import os

        from jarvis.observability.tracing import is_enabled
        for key in ("LANGFUSE_HOST", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
            os.environ.pop(key, None)
        assert is_enabled() is False

    def test_langfuse_init_failure_falls_back_to_noop(self):
        from jarvis.observability.tracing import _NoOpTracer, reset_tracer
        reset_tracer()
        env = {
            "LANGFUSE_HOST": "http://localhost:3000",
            "LANGFUSE_PUBLIC_KEY": "pk",
            "LANGFUSE_SECRET_KEY": "sk",
        }
        mock_langfuse = MagicMock()
        mock_langfuse.Langfuse.side_effect = RuntimeError("connection refused")
        with patch.dict("os.environ", env), \
             patch.dict("sys.modules", {"langfuse": mock_langfuse}), \
             patch("jarvis.observability.tracing._AVAILABLE", True):
            from jarvis.observability.tracing import get_tracer
            tracer = get_tracer()
        # Should fall back to NoOp
        assert isinstance(tracer, _NoOpTracer)
        reset_tracer()


# ---------------------------------------------------------------------------
# @observe_node decorator
# ---------------------------------------------------------------------------

class TestObserveNode:
    @pytest.mark.asyncio
    async def test_async_node_returns_result(self):
        from jarvis.observability.tracing import observe_node, reset_tracer
        reset_tracer()

        @observe_node("test_rag")
        async def rag_node(state):
            return {"result": "found"}

        result = await rag_node({"user_input": "hello"})
        assert result == {"result": "found"}
        reset_tracer()

    def test_sync_node_returns_result(self):
        from jarvis.observability.tracing import observe_node, reset_tracer
        reset_tracer()

        @observe_node("test_router")
        def router_node(state):
            return {"route": "rag"}

        result = router_node({"user_input": "hi"})
        assert result == {"route": "rag"}
        reset_tracer()

    @pytest.mark.asyncio
    async def test_async_node_propagates_exception(self):
        from jarvis.observability.tracing import observe_node, reset_tracer
        reset_tracer()

        @observe_node("failing_node")
        async def bad_node(state):
            raise ValueError("something broke")

        with pytest.raises(ValueError, match="something broke"):
            await bad_node({})
        reset_tracer()

    def test_sync_node_propagates_exception(self):
        from jarvis.observability.tracing import observe_node, reset_tracer
        reset_tracer()

        @observe_node("failing_sync")
        def bad_sync(state):
            raise RuntimeError("sync failure")

        with pytest.raises(RuntimeError, match="sync failure"):
            bad_sync({})
        reset_tracer()

    @pytest.mark.asyncio
    async def test_observe_calls_tracer(self):
        from jarvis.observability.tracing import observe_node, reset_tracer
        reset_tracer()

        mock_tracer = MagicMock()
        mock_span = MagicMock()
        mock_tracer.trace.return_value = mock_span
        mock_span.span.return_value = mock_span

        with patch("jarvis.observability.tracing.get_tracer", return_value=mock_tracer):
            @observe_node("instrumented")
            async def node(state):
                return {"ok": True}
            await node({"x": 1})

        mock_tracer.trace.assert_called_once()
        reset_tracer()


# ---------------------------------------------------------------------------
# _safe_dict
# ---------------------------------------------------------------------------

class TestSafeDict:
    def test_primitive_values_pass_through(self):
        from jarvis.observability.tracing import _safe_dict
        d = {"a": 1, "b": "hello", "c": True, "d": None, "e": [1, 2]}
        result = _safe_dict(d)
        assert result["a"] == 1
        assert result["b"] == "hello"
        assert result["c"] is True

    def test_non_serializable_becomes_string(self):
        from jarvis.observability.tracing import _safe_dict
        obj = object()
        result = _safe_dict({"key": obj})
        assert isinstance(result["key"], str)

    def test_non_dict_returns_empty(self):
        from jarvis.observability.tracing import _safe_dict
        assert _safe_dict("not a dict") == {}
        assert _safe_dict(None) == {}


# ---------------------------------------------------------------------------
# QueryMetrics + MetricsCollector
# ---------------------------------------------------------------------------

class TestQueryMetrics:
    def test_construction(self):
        from jarvis.observability.metrics import QueryMetrics
        m = QueryMetrics(query="test", route="rag", latency_ms=200.0)
        assert m.query == "test"
        assert m.success is True
        assert m.error is None
        assert m.timestamp > 0

    def test_custom_fields(self):
        from jarvis.observability.metrics import QueryMetrics
        m = QueryMetrics(
            query="q",
            route="llm",
            latency_ms=100.0,
            input_tokens=50,
            output_tokens=80,
            success=False,
            error="timeout",
        )
        assert m.input_tokens == 50
        assert m.success is False
        assert m.error == "timeout"


class TestMetricsCollector:
    def test_record_and_recent(self):
        from jarvis.observability.metrics import MetricsCollector, QueryMetrics
        c = MetricsCollector()
        c.record(QueryMetrics(query="q1", route="rag", latency_ms=100.0))
        c.record(QueryMetrics(query="q2", route="llm", latency_ms=200.0))
        assert len(c.recent()) == 2

    def test_recent_limit(self):
        from jarvis.observability.metrics import MetricsCollector, QueryMetrics
        c = MetricsCollector()
        for i in range(10):
            c.record(QueryMetrics(query=f"q{i}", route="rag", latency_ms=float(i * 10)))
        assert len(c.recent(5)) == 5

    def test_summary_empty(self):
        from jarvis.observability.metrics import MetricsCollector
        c = MetricsCollector()
        s = c.summary()
        assert s["total"] == 0

    def test_summary_with_data(self):
        from jarvis.observability.metrics import MetricsCollector, QueryMetrics
        c = MetricsCollector()
        for i, route in enumerate(["rag", "llm", "rag", "tools"]):
            c.record(QueryMetrics(
                query=f"q{i}", route=route,
                latency_ms=float((i + 1) * 100),
                success=(i != 2),
            ))
        s = c.summary()
        assert s["total"] == 4
        assert "p50_ms" in s
        assert "p95_ms" in s
        assert "routes" in s
        assert s["routes"]["rag"] == 2

    def test_success_rate(self):
        from jarvis.observability.metrics import MetricsCollector, QueryMetrics
        c = MetricsCollector()
        c.record(QueryMetrics(query="a", route="rag", latency_ms=100, success=True))
        c.record(QueryMetrics(query="b", route="rag", latency_ms=100, success=True))
        c.record(QueryMetrics(query="c", route="rag", latency_ms=100, success=False))
        s = c.summary()
        assert abs(s["success_rate"] - 2 / 3) < 0.01

    def test_buffer_size_limit(self):
        from jarvis.observability.metrics import MetricsCollector, QueryMetrics
        c = MetricsCollector(buffer_size=5)
        for i in range(10):
            c.record(QueryMetrics(query=f"q{i}", route="rag", latency_ms=100.0))
        assert len(c.recent(100)) == 5

    def test_clear(self):
        from jarvis.observability.metrics import MetricsCollector, QueryMetrics
        c = MetricsCollector()
        c.record(QueryMetrics(query="q", route="rag", latency_ms=100.0))
        c.clear()
        assert len(c.recent()) == 0

    def test_sqlite_persistence(self, tmp_path):
        from jarvis.observability.metrics import MetricsCollector, QueryMetrics
        db = str(tmp_path / "metrics.db")
        c = MetricsCollector(db_path=db)
        c.record(QueryMetrics(query="persist_me", route="rag", latency_ms=300.0))

        # Recreate collector from same DB — buffer is fresh but DB should have row
        c2 = MetricsCollector(db_path=db)
        import sqlite3
        conn = sqlite3.connect(db)
        count = conn.execute("SELECT COUNT(*) FROM query_metrics").fetchone()[0]
        conn.close()
        assert count == 1


# ---------------------------------------------------------------------------
# get_collector singleton
# ---------------------------------------------------------------------------

class TestGetCollector:
    def test_singleton(self):
        from jarvis.observability.metrics import get_collector, reset_collector
        reset_collector()
        c1 = get_collector()
        c2 = get_collector()
        assert c1 is c2
        reset_collector()

    def test_reset_gives_fresh_collector(self):
        from jarvis.observability.metrics import get_collector, reset_collector
        reset_collector()
        c1 = get_collector()
        reset_collector()
        c2 = get_collector()
        assert c1 is not c2
        reset_collector()


# ---------------------------------------------------------------------------
# Observability API endpoints
# ---------------------------------------------------------------------------

class TestObservabilityEndpoints:
    def test_metrics_endpoint(self):
        from unittest.mock import MagicMock, patch

        from fastapi.testclient import TestClient

        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/observability/metrics")
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "recent" in data

    def test_tracing_status_endpoint(self):
        from unittest.mock import MagicMock, patch

        from fastapi.testclient import TestClient

        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/observability/tracing/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "enabled" in data
        assert "langfuse_installed" in data

    def test_metrics_reflects_recorded_queries(self):
        from unittest.mock import AsyncMock, MagicMock, patch

        from fastapi.testclient import TestClient

        from jarvis.observability.metrics import reset_collector

        reset_collector()
        mock_result = {"final_response": "ok", "intent": None, "route": "rag"}
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.graph.main_graph.run_turn", new=AsyncMock(return_value=mock_result)):
            from api.main import app
            with TestClient(app) as c:
                c.post("/query", json={"text": "test query"})
                resp = c.get("/observability/metrics")

        data = resp.json()
        assert data["summary"]["total"] >= 1
        reset_collector()


# ---------------------------------------------------------------------------
# Eval runner (unit, no network)
# ---------------------------------------------------------------------------

class TestEvalRunner:
    def test_load_dataset(self):
        from tests.evals.run_eval import EvalRunner
        runner = EvalRunner()
        dataset = runner.load_dataset()
        assert len(dataset) >= 10
        assert all("id" in item and "input" in item for item in dataset)

    def test_keyword_recall_all_present(self):
        from tests.evals.run_eval import EvalRunner
        recall = EvalRunner._keyword_recall("RSA is an asymmetric key algorithm", ["RSA", "asymmetric", "key"])
        assert recall == 1.0

    def test_keyword_recall_partial(self):
        from tests.evals.run_eval import EvalRunner
        recall = EvalRunner._keyword_recall("RSA is great", ["RSA", "asymmetric", "key"])
        assert abs(recall - 1 / 3) < 0.01

    def test_keyword_recall_empty_keywords(self):
        from tests.evals.run_eval import EvalRunner
        recall = EvalRunner._keyword_recall("anything", [])
        assert recall == 1.0

    def test_summary_empty(self):
        from tests.evals.run_eval import EvalRunner
        assert EvalRunner.summary([]) == {}

    def test_eval_result_to_dict(self):
        from tests.evals.run_eval import EvalResult
        r = EvalResult(id="gen-001", input="test")
        d = r.to_dict()
        assert d["id"] == "gen-001"
        assert "keyword_recall" in d

    def test_summary_with_results(self):
        from tests.evals.run_eval import EvalResult, EvalRunner
        results = [
            EvalResult(id="1", input="q1", response="RSA asymmetric key",
                       expected_keywords=["RSA", "asymmetric"], keyword_recall=1.0,
                       expected_route="rag", actual_route="rag",
                       route_correct=True, latency_ms=200.0, success=True),
            EvalResult(id="2", input="q2", response="partial",
                       expected_keywords=["RSA", "asymmetric"], keyword_recall=0.5,
                       expected_route="rag", actual_route="llm",
                       route_correct=False, latency_ms=400.0, success=True),
        ]
        s = EvalRunner.summary(results)
        assert s["total"] == 2
        assert s["success_rate"] == 1.0
        assert abs(s["keyword_recall_avg"] - 0.75) < 0.01
        assert s["route_accuracy"] == 0.5
