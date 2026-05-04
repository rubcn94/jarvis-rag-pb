"""Tests for Phase 5 — FastAPI backend (api/)."""
from __future__ import annotations

import io
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _client(**kwargs):
    """Return TestClient with LangGraph startup mocked."""
    with patch("api.deps.get_graph_app", return_value=MagicMock()):
        from api.main import app
        return TestClient(app, **kwargs)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class TestSchemas:
    def test_query_request_defaults(self):
        from api.schemas import QueryRequest
        req = QueryRequest(text="hello")
        assert req.thread_id == "default"
        assert req.stream is False

    def test_query_request_rejects_empty_text(self):
        from pydantic import ValidationError

        from api.schemas import QueryRequest
        with pytest.raises(ValidationError):
            QueryRequest(text="")

    def test_query_response_defaults(self):
        from api.schemas import QueryResponse
        r = QueryResponse(response="hi", thread_id="t1")
        assert r.intent is None
        assert r.route is None
        assert r.latency_ms == 0.0

    def test_ingest_request_defaults(self):
        from api.schemas import IngestRequest
        req = IngestRequest(source="/tmp/doc.pdf")
        assert req.metadata == {}

    def test_ingest_response_no_error(self):
        from api.schemas import IngestResponse
        r = IngestResponse(success=True, chunks_added=5, source="doc.pdf")
        assert r.error is None

    def test_search_request_defaults(self):
        from api.schemas import SearchRequest
        req = SearchRequest(query="what is AI?")
        assert req.top_k == 5
        assert req.threshold == 0.0

    def test_search_result_optional_source(self):
        from api.schemas import SearchResult
        r = SearchResult(content="Some text", score=0.9)
        assert r.source is None
        assert r.metadata == {}

    def test_search_response_structure(self):
        from api.schemas import SearchResponse, SearchResult
        r = SearchResponse(
            results=[SearchResult(content="x", score=0.8)],
            query="test",
            total=1,
        )
        assert len(r.results) == 1
        assert r.total == 1

    def test_stt_response(self):
        from api.schemas import STTResponse
        r = STTResponse(
            text="hello",
            language="en",
            language_probability=0.99,
            duration_s=2.5,
            latency_ms=300.0,
        )
        assert r.text == "hello"
        assert r.language_probability == 0.99

    def test_tts_request_defaults(self):
        from api.schemas import TTSRequest
        req = TTSRequest(text="hola")
        assert req.language == "es"
        assert req.backend is None

    def test_health_response_defaults(self):
        from api.schemas import HealthResponse
        r = HealthResponse(llm_providers=["ollama"], tts_backends=["gtts"])
        assert r.status == "ok"
        assert r.version == "1.0.0"

    def test_tool_info(self):
        from api.schemas import ToolInfo
        t = ToolInfo(
            name="calculator",
            description="math ops",
            server="builtin",
            inputSchema={"type": "object", "properties": {}},
        )
        assert t.name == "calculator"

    def test_tool_call_request_default_args(self):
        from api.schemas import ToolCallRequest
        req = ToolCallRequest(tool_name="calculator")
        assert req.arguments == {}

    def test_tool_call_response_no_error(self):
        from api.schemas import ToolCallResponse
        r = ToolCallResponse(result=42, tool_name="calculator", success=True)
        assert r.error is None


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------

class TestHealthEndpoint:
    def test_health_returns_ok(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["version"] == "1.0.0"
        assert isinstance(data["llm_providers"], list)
        assert isinstance(data["tts_backends"], list)

    def test_health_accessible_without_api_key(self):
        import api.main as main_mod
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_API_KEY", "some-key"):
            with TestClient(main_mod.app) as c:
                resp = c.get("/health")
        assert resp.status_code == 200

    def test_health_providers_on_failure(self):
        """Health still returns 200 even when LLMRouter/TTSRouter cannot be imported."""
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.llm.LLMRouter", side_effect=Exception("no llm")):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


# ---------------------------------------------------------------------------
# Query endpoint
# ---------------------------------------------------------------------------

class TestQueryEndpoint:
    def test_post_query_success(self):
        mock_result = {
            "final_response": "Hello, I am JARVIS",
            "intent": "greeting",
            "route": "llm",
        }
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.graph.main_graph.run_turn", new=AsyncMock(return_value=mock_result)):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post("/query", json={"text": "hello"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["response"] == "Hello, I am JARVIS"
        assert data["intent"] == "greeting"
        assert data["route"] == "llm"
        assert data["thread_id"] == "default"
        assert data["latency_ms"] >= 0

    def test_post_query_custom_thread_id(self):
        mock_result = {"final_response": "ok", "intent": None, "route": None}
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.graph.main_graph.run_turn", new=AsyncMock(return_value=mock_result)):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post("/query", json={"text": "hi", "thread_id": "session-42"})
        assert resp.json()["thread_id"] == "session-42"

    def test_post_query_empty_text_rejected(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app, raise_server_exceptions=False) as c:
                resp = c.post("/query", json={"text": ""})
        assert resp.status_code == 422

    def test_post_query_missing_text_rejected(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app, raise_server_exceptions=False) as c:
                resp = c.post("/query", json={})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# RAG endpoints
# ---------------------------------------------------------------------------

class TestRAGEndpoints:
    @staticmethod
    def _mock_rag_module(chunks_added=10):
        mock_pipeline = MagicMock()
        mock_pipeline.ingest.return_value = {"chunks_added": chunks_added}
        mock_pipeline.query.return_value = []
        return MagicMock(RAGPipeline=MagicMock(return_value=mock_pipeline)), mock_pipeline

    def test_ingest_success(self):
        mock_mod, mock_pipeline = self._mock_rag_module(chunks_added=10)
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.dict("sys.modules", {"rag_pipeline": mock_mod}):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post("/ingest", json={"source": "/tmp/doc.pdf"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["source"] == "/tmp/doc.pdf"

    def test_ingest_503_when_module_missing(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.dict("sys.modules", {"rag_pipeline": None}):
            from api.main import app
            with TestClient(app, raise_server_exceptions=False) as c:
                resp = c.post("/ingest", json={"source": "/tmp/doc.pdf"})
        assert resp.status_code == 503

    def test_ingest_file_success(self):
        mock_mod, _ = self._mock_rag_module(chunks_added=3)
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.dict("sys.modules", {"rag_pipeline": mock_mod}):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post(
                    "/ingest/file",
                    files={"file": ("test.txt", io.BytesIO(b"hello world"), "text/plain")},
                )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    def test_search_success(self):
        mock_pipeline = MagicMock()
        mock_pipeline.query.return_value = [
            {"content": "RAG result", "score": 0.95, "source": "doc.pdf", "metadata": {}},
        ]
        mock_mod = MagicMock(RAGPipeline=MagicMock(return_value=mock_pipeline))
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.dict("sys.modules", {"rag_pipeline": mock_mod}):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post("/search", json={"query": "what is AI?"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["results"][0]["score"] == 0.95
        assert data["query"] == "what is AI?"

    def test_search_threshold_filters_low_scores(self):
        mock_pipeline = MagicMock()
        mock_pipeline.query.return_value = [
            {"content": "low score", "score": 0.1},
            {"content": "high score", "score": 0.9},
        ]
        mock_mod = MagicMock(RAGPipeline=MagicMock(return_value=mock_pipeline))
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.dict("sys.modules", {"rag_pipeline": mock_mod}):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post("/search", json={"query": "test", "threshold": 0.5})
        data = resp.json()
        assert data["total"] == 1
        assert data["results"][0]["content"] == "high score"

    def test_search_503_when_module_missing(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.dict("sys.modules", {"rag_pipeline": None}):
            from api.main import app
            with TestClient(app, raise_server_exceptions=False) as c:
                resp = c.post("/search", json={"query": "test"})
        assert resp.status_code == 503


# ---------------------------------------------------------------------------
# Voice endpoints
# ---------------------------------------------------------------------------

class TestVoiceEndpoints:
    def test_stt_success(self):
        from jarvis.voice.stt import STTResult
        mock_result = STTResult(
            text="hello world",
            language="en",
            language_probability=0.99,
            segments=[],
            duration_s=2.0,
            latency_ms=150.0,
        )
        mock_stt_instance = MagicMock()
        mock_stt_instance.transcribe.return_value = mock_result

        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.voice.stt.FasterWhisperSTT", return_value=mock_stt_instance):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post(
                    "/voice/stt",
                    files={"file": ("audio.wav", io.BytesIO(b"RIFF...."), "audio/wav")},
                )
        assert resp.status_code == 200
        data = resp.json()
        assert data["text"] == "hello world"
        assert data["language"] == "en"
        assert data["language_probability"] == 0.99
        assert data["duration_s"] == 2.0

    def test_stt_returns_latency(self):
        from jarvis.voice.stt import STTResult
        mock_result = STTResult(
            text="test",
            language="es",
            language_probability=0.95,
            segments=[],
            duration_s=1.0,
            latency_ms=200.0,
        )
        mock_stt_instance = MagicMock()
        mock_stt_instance.transcribe.return_value = mock_result
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.voice.stt.FasterWhisperSTT", return_value=mock_stt_instance):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post(
                    "/voice/stt",
                    files={"file": ("audio.mp3", io.BytesIO(b"ID3...."), "audio/mpeg")},
                )
        assert resp.json()["latency_ms"] == 200.0

    def test_tts_kokoro_backend(self, tmp_path):
        fake_wav = tmp_path / "fake.wav"
        fake_wav.write_bytes(b"RIFF" + b"\x00" * 40)

        def _synthesize(text, path, language="en"):
            import shutil
            shutil.copy(str(fake_wav), path)
            return True

        mock_kokoro = MagicMock()
        mock_kokoro.synthesize_to_file.side_effect = _synthesize

        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.voice.tts.KokoroBackend", return_value=mock_kokoro):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post("/voice/tts", json={"text": "hello", "language": "en", "backend": "kokoro"})
        assert resp.status_code == 200

    def test_tts_synthesis_failure_returns_500(self):
        mock_backend = MagicMock()
        mock_backend.synthesize_to_file.return_value = False

        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.voice.tts.KokoroBackend", return_value=mock_backend):
            from api.main import app
            with TestClient(app, raise_server_exceptions=False) as c:
                resp = c.post("/voice/tts", json={"text": "hello", "backend": "kokoro"})
        assert resp.status_code == 500


# ---------------------------------------------------------------------------
# Tools endpoints
# ---------------------------------------------------------------------------

class TestToolsEndpoints:
    @staticmethod
    def _make_registry():
        mock_registry = MagicMock()
        mock_registry.list_tools.return_value = ["calculator", "web_search"]
        mock_registry.list_categories.return_value = ["builtin", "search"]
        mock_registry.get_tool_info.side_effect = lambda name: {
            "name": name,
            "description": f"{name} tool",
            "category": "builtin",
            "parameters": [
                {"name": "query", "type": "string", "description": "input"},
            ],
        }
        return mock_registry

    def test_list_tools(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.tools.ToolRegistry", return_value=self._make_registry()):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/tools")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data["tools"], list)
        assert len(data["tools"]) == 2
        names = [t["name"] for t in data["tools"]]
        assert "calculator" in names
        assert "web_search" in names

    def test_list_tools_includes_servers(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.tools.ToolRegistry", return_value=self._make_registry()):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/tools")
        data = resp.json()
        assert "servers" in data
        assert "builtin" in data["servers"]

    def test_call_tool_success(self):
        mock_result = MagicMock()
        mock_result.data = {"answer": 42}
        mock_result.success = True
        mock_result.error = None

        mock_registry = MagicMock()
        mock_registry.execute_tool.return_value = mock_result

        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch("jarvis.tools.ToolRegistry", return_value=mock_registry):
            from api.main import app
            with TestClient(app) as c:
                resp = c.post(
                    "/tools/call",
                    json={"tool_name": "calculator", "arguments": {"a": 1, "b": 2}},
                )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["tool_name"] == "calculator"
        assert data["error"] is None

    def test_call_tool_missing_name_rejected(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app, raise_server_exceptions=False) as c:
                resp = c.post("/tools/call", json={})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# API key middleware
# ---------------------------------------------------------------------------

class TestAPIKeyMiddleware:
    def test_health_bypasses_auth(self):
        import api.main as main_mod
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_API_KEY", "super-secret"):
            with TestClient(main_mod.app) as c:
                resp = c.get("/health")
        assert resp.status_code == 200

    def test_protected_endpoint_without_key_returns_401(self):
        import api.main as main_mod
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_API_KEY", "super-secret"):
            with TestClient(main_mod.app, raise_server_exceptions=False) as c:
                resp = c.post("/query", json={"text": "hello"})
        assert resp.status_code == 401

    def test_protected_endpoint_with_correct_key_passes(self):
        mock_result = {"final_response": "ok", "intent": None, "route": None}
        import api.main as main_mod
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_API_KEY", "super-secret"), \
             patch("jarvis.graph.main_graph.run_turn", new=AsyncMock(return_value=mock_result)):
            with TestClient(main_mod.app) as c:
                resp = c.post(
                    "/query",
                    json={"text": "hello"},
                    headers={"X-API-Key": "super-secret"},
                )
        assert resp.status_code == 200

    def test_protected_endpoint_with_wrong_key_returns_401(self):
        import api.main as main_mod
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_API_KEY", "super-secret"):
            with TestClient(main_mod.app, raise_server_exceptions=False) as c:
                resp = c.post(
                    "/query",
                    json={"text": "hello"},
                    headers={"X-API-Key": "wrong-key"},
                )
        assert resp.status_code == 401

    def test_no_api_key_configured_allows_all(self):
        mock_result = {"final_response": "ok", "intent": None, "route": None}
        import api.main as main_mod
        with patch("api.deps.get_graph_app", return_value=MagicMock()), \
             patch.object(main_mod, "_API_KEY", ""), \
             patch("jarvis.graph.main_graph.run_turn", new=AsyncMock(return_value=mock_result)):
            with TestClient(main_mod.app) as c:
                resp = c.post("/query", json={"text": "hello"})
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Process-time response header
# ---------------------------------------------------------------------------

class TestProcessTimeHeader:
    def test_x_process_time_ms_present(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/health")
        assert "x-process-time-ms" in resp.headers

    def test_x_process_time_ms_is_numeric(self):
        with patch("api.deps.get_graph_app", return_value=MagicMock()):
            from api.main import app
            with TestClient(app) as c:
                resp = c.get("/health")
        val = float(resp.headers["x-process-time-ms"])
        assert val >= 0.0


# ---------------------------------------------------------------------------
# Deps singleton
# ---------------------------------------------------------------------------

class TestDeps:
    def test_get_graph_app_returns_singleton(self):
        import api.deps as deps_mod
        original = deps_mod._graph_app
        try:
            mock_graph = MagicMock()
            deps_mod._graph_app = mock_graph
            from api.deps import get_graph_app
            assert get_graph_app() is mock_graph
            assert get_graph_app() is mock_graph
        finally:
            deps_mod._graph_app = original

    def test_get_graph_app_calls_build_once(self):
        import api.deps as deps_mod
        original = deps_mod._graph_app
        try:
            deps_mod._graph_app = None
            mock_graph = MagicMock()
            with patch("jarvis.graph.main_graph.build_graph_with_memory", return_value=mock_graph) as mock_build:
                from api.deps import get_graph_app
                g1 = get_graph_app()
                g2 = get_graph_app()
            assert g1 is g2
            mock_build.assert_called_once()
        finally:
            deps_mod._graph_app = original
