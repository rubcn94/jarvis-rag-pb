"""Phase 3 LangGraph tests — state, nodes, routing, checkpointing, sub-agents.

Tests never launch real LLM calls or real tool executors — all heavy
dependencies are mocked.  The graph structure and routing logic are verified
with controlled state.
"""

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

pytest.importorskip("langgraph")


# ---------------------------------------------------------------------------
# State schema
# ---------------------------------------------------------------------------


class TestJarvisState:
    def test_state_is_typeddict(self):
        from typing import get_type_hints

        from jarvis.graph.state import JarvisState

        hints = get_type_hints(JarvisState)
        assert "user_input" in hints
        assert "intent" in hints
        assert "route" in hints
        assert "final_response" in hints

    def test_state_has_tool_and_rag_results(self):
        from typing import get_type_hints

        from jarvis.graph.state import JarvisState

        hints = get_type_hints(JarvisState)
        assert "tool_results" in hints
        assert "rag_results" in hints
        assert "conversation_history" in hints

    def test_state_minimal_construction(self):
        state = {"user_input": "hola"}
        assert state["user_input"] == "hola"

    def test_state_full_construction(self):
        state = {
            "user_input": "busca información",
            "intent": "search_rag",
            "entities": {},
            "nlu_confidence": 0.85,
            "nlu_backend": "regex",
            "route": "rag",
            "tool_results": [],
            "rag_results": [{"content": "resultado", "score": 0.9}],
            "final_response": "Aquí tienes:",
            "conversation_history": [],
            "error": None,
        }
        assert state["route"] == "rag"
        assert len(state["rag_results"]) == 1


# ---------------------------------------------------------------------------
# NLU node
# ---------------------------------------------------------------------------


class TestNLUNode:
    @pytest.mark.asyncio
    async def test_empty_input(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": ""})
        assert result["intent"] == "unknown"
        assert result["nlu_confidence"] == 0.0

    @pytest.mark.asyncio
    async def test_greeting_detected(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": "hola, buenos días"})
        assert result["intent"] == "greeting"
        assert result["nlu_backend"] == "regex"

    @pytest.mark.asyncio
    async def test_git_status_detected(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": "git status del repo"})
        assert result["intent"] == "git_status"

    @pytest.mark.asyncio
    async def test_search_rag_detected(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": "busca información sobre embeddings"})
        assert result["intent"] == "search_rag"

    @pytest.mark.asyncio
    async def test_research_detected(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": "investiga las últimas novedades de LLMs"})
        assert result["intent"] == "research"

    @pytest.mark.asyncio
    async def test_code_task_detected(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": "escribe código para parsear JSON"})
        assert result["intent"] == "code_task"

    @pytest.mark.asyncio
    async def test_schedule_detected(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": "agenda una reunión mañana"})
        assert result["intent"] == "schedule"

    @pytest.mark.asyncio
    async def test_unknown_falls_to_general(self):
        from jarvis.graph.nodes import nlu_node

        result = await nlu_node({"user_input": "xyzzy frobnicate"})
        assert result["intent"] == "general_query"
        assert result["nlu_backend"] == "regex"

    @pytest.mark.asyncio
    async def test_rasa_skipped_when_unavailable(self):
        from jarvis.graph.nodes import nlu_node

        with patch("jarvis.graph.nodes.get_rasa_adapter", side_effect=ImportError):
            result = await nlu_node({"user_input": "hola"})
        assert result["nlu_backend"] == "regex"

    @pytest.mark.asyncio
    async def test_rasa_used_when_high_confidence(self):
        from jarvis.graph.nodes import nlu_node

        mock_adapter = MagicMock()
        mock_adapter.is_available.return_value = True
        mock_adapter.parse_async = AsyncMock(
            return_value={
                "intent": {"name": "rasa_intent", "confidence": 0.95},
                "entities": [{"entity": "city", "value": "Madrid"}],
            }
        )
        with patch("jarvis.graph.nodes.get_rasa_adapter", return_value=mock_adapter):
            result = await nlu_node({"user_input": "algo"})
        assert result["intent"] == "rasa_intent"
        assert result["nlu_backend"] == "rasa"
        assert result["entities"]["city"] == "Madrid"

    @pytest.mark.asyncio
    async def test_rasa_fallback_on_low_confidence(self):
        from jarvis.graph.nodes import nlu_node

        mock_adapter = MagicMock()
        mock_adapter.is_available.return_value = True
        mock_adapter.parse_async = AsyncMock(
            return_value={
                "intent": {"name": "uncertain", "confidence": 0.40},
                "entities": [],
            }
        )
        with patch("jarvis.graph.nodes.get_rasa_adapter", return_value=mock_adapter):
            result = await nlu_node({"user_input": "git status"})
        assert result["nlu_backend"] == "regex"


# ---------------------------------------------------------------------------
# Router node + route_logic
# ---------------------------------------------------------------------------


class TestRouterNode:
    @pytest.mark.asyncio
    async def test_rag_route(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "search_rag"})
        assert result["route"] == "rag"

    @pytest.mark.asyncio
    async def test_tools_route_git(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "git_status"})
        assert result["route"] == "tools"

    @pytest.mark.asyncio
    async def test_tools_route_system(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "system_info"})
        assert result["route"] == "tools"

    @pytest.mark.asyncio
    async def test_sub_agent_researcher(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "research"})
        assert result["route"] == "sub_agent"
        assert result["sub_agent"] == "researcher"

    @pytest.mark.asyncio
    async def test_sub_agent_coder(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "code_task"})
        assert result["route"] == "sub_agent"
        assert result["sub_agent"] == "coder"

    @pytest.mark.asyncio
    async def test_sub_agent_scheduler(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "schedule"})
        assert result["route"] == "sub_agent"
        assert result["sub_agent"] == "scheduler"

    @pytest.mark.asyncio
    async def test_direct_route_for_greeting(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "greeting"})
        assert result["route"] == "direct"

    @pytest.mark.asyncio
    async def test_direct_route_default(self):
        from jarvis.graph.nodes import router_node

        result = await router_node({"intent": "general_query"})
        assert result["route"] == "direct"

    def test_route_logic_returns_route_key(self):
        from jarvis.graph.nodes import route_logic

        assert route_logic({"route": "rag"}) == "rag"
        assert route_logic({"route": "tools"}) == "tools"
        assert route_logic({"route": "sub_agent"}) == "sub_agent"
        assert route_logic({"route": "direct"}) == "direct"

    def test_route_logic_defaults_to_direct(self):
        from jarvis.graph.nodes import route_logic

        assert route_logic({}) == "direct"


# ---------------------------------------------------------------------------
# RAG node
# ---------------------------------------------------------------------------


class TestRAGNode:
    @pytest.mark.asyncio
    async def test_rag_node_returns_list(self):
        from jarvis.graph.nodes import rag_node

        mock_pipeline = MagicMock()
        mock_pipeline.query.return_value = [
            {"content": "chunk A", "score": 0.9, "source": "doc1"},
            {"content": "chunk B", "score": 0.7, "source": "doc2"},
        ]
        with patch("jarvis.graph.nodes.RAGPipeline", return_value=mock_pipeline):
            result = await rag_node({"user_input": "embeddings"})
        assert "rag_results" in result
        assert len(result["rag_results"]) == 2
        assert result["rag_results"][0]["content"] == "chunk A"

    @pytest.mark.asyncio
    async def test_rag_node_graceful_on_error(self):
        from jarvis.graph.nodes import rag_node

        with patch("jarvis.graph.nodes.RAGPipeline", side_effect=ImportError):
            result = await rag_node({"user_input": "query"})
        assert result["rag_results"] == []

    @pytest.mark.asyncio
    async def test_rag_node_empty_results(self):
        from jarvis.graph.nodes import rag_node

        mock_pipeline = MagicMock()
        mock_pipeline.query.return_value = []
        with patch("jarvis.graph.nodes.RAGPipeline", return_value=mock_pipeline):
            result = await rag_node({"user_input": "nada"})
        assert result["rag_results"] == []


# ---------------------------------------------------------------------------
# Tools node
# ---------------------------------------------------------------------------


class TestToolsNode:
    @pytest.mark.asyncio
    async def test_tools_node_git_status(self):
        from jarvis.graph.nodes import tools_node
        from jarvis.tools.tool_registry import ToolResult

        mock_registry = MagicMock()
        mock_registry.execute_tool.return_value = ToolResult(success=True, data="On branch main")

        with patch("jarvis.graph.nodes.ToolRegistry", return_value=mock_registry):
            result = await tools_node({"intent": "git_status", "entities": {}})

        assert "tool_results" in result
        assert result["tool_results"][0]["tool"] == "git_status"
        assert result["tool_results"][0]["success"] is True

    @pytest.mark.asyncio
    async def test_tools_node_unknown_intent(self):
        from jarvis.graph.nodes import tools_node

        result = await tools_node({"intent": "nonexistent", "entities": {}})
        assert "error" in result
        assert result["tool_results"] == []

    @pytest.mark.asyncio
    async def test_tools_node_handles_exception(self):
        from jarvis.graph.nodes import tools_node

        with patch("jarvis.graph.nodes.ToolRegistry", side_effect=Exception("boom")):
            result = await tools_node({"intent": "git_status", "entities": {}})
        assert result["tool_results"][0]["success"] is False


# ---------------------------------------------------------------------------
# Synthesize node
# ---------------------------------------------------------------------------


class TestSynthesizeNode:
    @pytest.mark.asyncio
    async def test_template_fallback_no_llm(self):
        from jarvis.graph.nodes import synthesize_node

        with patch("jarvis.graph.nodes._llm_synthesize", return_value=None):
            result = await synthesize_node(
                {
                    "intent": "greeting",
                    "user_input": "hola",
                    "rag_results": [],
                    "tool_results": [],
                }
            )
        assert "final_response" in result
        assert len(result["final_response"]) > 0

    @pytest.mark.asyncio
    async def test_rag_result_in_template(self):
        from jarvis.graph.nodes import synthesize_node

        with patch("jarvis.graph.nodes._llm_synthesize", return_value=None):
            result = await synthesize_node(
                {
                    "intent": "search_rag",
                    "user_input": "embeddings",
                    "rag_results": [{"content": "BGE-M3 produces 1024-dim vectors", "score": 0.95}],
                    "tool_results": [],
                }
            )
        assert "BGE-M3" in result["final_response"]

    @pytest.mark.asyncio
    async def test_tool_success_in_template(self):
        from jarvis.graph.nodes import synthesize_node

        with patch("jarvis.graph.nodes._llm_synthesize", return_value=None):
            result = await synthesize_node(
                {
                    "intent": "git_status",
                    "user_input": "git status",
                    "rag_results": [],
                    "tool_results": [
                        {"tool": "git_status", "success": True, "data": "On branch main"}
                    ],
                }
            )
        assert "git_status" in result["final_response"]

    @pytest.mark.asyncio
    async def test_llm_response_used_when_available(self):
        from jarvis.graph.nodes import synthesize_node

        with patch("jarvis.graph.nodes._llm_synthesize", return_value="LLM answer"):
            result = await synthesize_node(
                {
                    "intent": "general_query",
                    "user_input": "¿qué es LangGraph?",
                    "rag_results": [],
                    "tool_results": [],
                }
            )
        assert result["final_response"] == "LLM answer"

    @pytest.mark.asyncio
    async def test_conversation_history_appended(self):
        from jarvis.graph.nodes import synthesize_node

        with patch("jarvis.graph.nodes._llm_synthesize", return_value="respuesta"):
            result = await synthesize_node(
                {
                    "intent": "greeting",
                    "user_input": "hola",
                    "rag_results": [],
                    "tool_results": [],
                }
            )
        assert "conversation_history" in result
        history = result["conversation_history"]
        assert any(m["role"] == "user" for m in history)
        assert any(m["role"] == "assistant" for m in history)

    @pytest.mark.asyncio
    async def test_error_in_state_reflected(self):
        from jarvis.graph.nodes import synthesize_node

        with patch("jarvis.graph.nodes._llm_synthesize", return_value=None):
            result = await synthesize_node(
                {
                    "intent": "tools",
                    "user_input": "run",
                    "rag_results": [],
                    "tool_results": [],
                    "error": "Something went wrong",
                }
            )
        assert "Something went wrong" in result["final_response"]


# ---------------------------------------------------------------------------
# Main graph structure
# ---------------------------------------------------------------------------


class TestMainGraph:
    def test_build_graph_returns_compiled_app(self):
        from jarvis.graph.main_graph import build_graph

        app = build_graph()
        assert app is not None

    def test_build_graph_with_memory(self):
        from jarvis.graph.main_graph import build_graph_with_memory

        app = build_graph_with_memory()
        assert app is not None

    def test_graph_has_expected_nodes(self):
        from jarvis.graph.main_graph import build_graph

        app = build_graph()
        nodes = set(app.get_graph().nodes.keys())
        expected = {"nlu", "router", "rag", "tools", "sub_agent", "synthesize"}
        assert expected.issubset(nodes)

    @pytest.mark.asyncio
    async def test_graph_greeting_end_to_end(self):
        """Full graph run: greeting → direct → synthesize."""
        from jarvis.graph.main_graph import build_graph_with_memory

        app = build_graph_with_memory()
        with patch("jarvis.graph.nodes._llm_synthesize", return_value="Hola! Soy JARVIS."):
            result = await app.ainvoke(
                {"user_input": "hola"},
                config={"configurable": {"thread_id": "test-greeting"}},
            )
        assert "final_response" in result
        assert len(result["final_response"]) > 0

    @pytest.mark.asyncio
    async def test_graph_rag_route(self):
        from jarvis.graph.main_graph import build_graph_with_memory

        app = build_graph_with_memory()
        with (
            patch("jarvis.graph.nodes.RAGPipeline") as MockRAG,
            patch("jarvis.graph.nodes._llm_synthesize", return_value="RAG answer"),
        ):
            MockRAG.return_value.query.return_value = [{"content": "result", "score": 0.9}]
            result = await app.ainvoke(
                {"user_input": "busca información sobre vectores"},
                config={"configurable": {"thread_id": "test-rag"}},
            )
        assert result.get("route") == "rag"
        assert result.get("final_response") == "RAG answer"

    @pytest.mark.asyncio
    async def test_graph_tools_route(self):
        from jarvis.graph.main_graph import build_graph_with_memory
        from jarvis.tools.tool_registry import ToolResult

        app = build_graph_with_memory()
        mock_registry = MagicMock()
        mock_registry.execute_tool.return_value = ToolResult(success=True, data="clean")

        with (
            patch("jarvis.graph.nodes.ToolRegistry", return_value=mock_registry),
            patch("jarvis.graph.nodes._llm_synthesize", return_value="Tool done"),
        ):
            result = await app.ainvoke(
                {"user_input": "git status del repo"},
                config={"configurable": {"thread_id": "test-tools"}},
            )
        assert result.get("route") == "tools"

    @pytest.mark.asyncio
    async def test_graph_multi_turn_memory(self):
        """Second turn should have access to conversation history."""
        from jarvis.graph.main_graph import build_graph_with_memory

        app = build_graph_with_memory()
        config = {"configurable": {"thread_id": "test-memory"}}

        with patch("jarvis.graph.nodes._llm_synthesize", return_value="Turn 1"):
            await app.ainvoke({"user_input": "hola"}, config=config)

        with patch("jarvis.graph.nodes._llm_synthesize", return_value="Turn 2"):
            result2 = await app.ainvoke({"user_input": "¿qué dijiste antes?"}, config=config)

        assert result2 is not None


# ---------------------------------------------------------------------------
# Sub-agents
# ---------------------------------------------------------------------------


class TestSubAgentGraphs:
    def test_researcher_graph_builds(self):
        from jarvis.graph.sub_agents import build_researcher_graph

        app = build_researcher_graph()
        assert app is not None

    def test_coder_graph_builds(self):
        from jarvis.graph.sub_agents import build_coder_graph

        app = build_coder_graph()
        assert app is not None

    def test_scheduler_graph_builds(self):
        from jarvis.graph.sub_agents import build_scheduler_graph

        app = build_scheduler_graph()
        assert app is not None

    @pytest.mark.asyncio
    async def test_researcher_end_to_end(self):
        from jarvis.graph.sub_agents import build_researcher_graph

        app = build_researcher_graph()
        with (
            patch("jarvis.graph.sub_agents.RAGPipeline") as MockRAG,
            patch("jarvis.graph.sub_agents.WebBrowserTool") as MockWeb,
            patch("jarvis.graph.nodes._llm_synthesize", return_value="Research done"),
        ):
            MockRAG.return_value.query.return_value = []
            MockWeb.return_value.execute.return_value = MagicMock(success=False)
            result = await app.ainvoke({"user_input": "investiga LangGraph"})
        assert result.get("final_response") == "Research done"

    @pytest.mark.asyncio
    async def test_coder_end_to_end(self):
        from jarvis.graph.sub_agents import build_coder_graph

        app = build_coder_graph()
        with (
            patch("jarvis.graph.sub_agents.GitStatusTool") as MockGit,
            patch("jarvis.graph.nodes._llm_synthesize", return_value="Code done"),
        ):
            MockGit.return_value.execute.return_value = MagicMock(success=True, data="clean")
            result = await app.ainvoke({"user_input": "escribe código"})
        assert result.get("final_response") == "Code done"

    @pytest.mark.asyncio
    async def test_sub_agent_node_unknown(self):
        from jarvis.graph.sub_agents import sub_agent_node

        result = await sub_agent_node({"sub_agent": "nonexistent", "user_input": "test"})
        assert "error" in result
        assert "nonexistent" in result["error"]

    @pytest.mark.asyncio
    async def test_sub_agent_dispatcher_researcher(self):
        from jarvis.graph.sub_agents import _SUB_AGENT_BUILDERS, sub_agent_node

        mock_app = AsyncMock()
        mock_app.ainvoke.return_value = {
            "final_response": "researcher done",
            "rag_results": [],
            "tool_results": [],
        }

        original = _SUB_AGENT_BUILDERS.get("researcher")
        try:
            _SUB_AGENT_BUILDERS["researcher"] = lambda: mock_app
            result = await sub_agent_node({"sub_agent": "researcher", "user_input": "research X"})
        finally:
            if original is not None:
                _SUB_AGENT_BUILDERS["researcher"] = original
        assert result["final_response"] == "researcher done"


# ---------------------------------------------------------------------------
# SQLite checkpointing (file-system)
# ---------------------------------------------------------------------------


class TestSQLiteCheckpointing:
    def test_build_graph_with_sqlite_returns_context_manager(self, tmp_path):
        """build_graph_with_sqlite returns an async context manager."""
        from jarvis.graph.main_graph import build_graph_with_sqlite

        db = tmp_path / "test.db"
        ctx = build_graph_with_sqlite(str(db))
        assert hasattr(ctx, "__aenter__")
        assert hasattr(ctx, "__aexit__")

    @pytest.mark.asyncio
    async def test_sqlite_persists_state(self, tmp_path):
        from jarvis.graph.main_graph import build_graph_with_sqlite

        db = tmp_path / "jarvis.db"
        config = {"configurable": {"thread_id": "sqlite-test"}}

        with patch("jarvis.graph.nodes._llm_synthesize", return_value="persisted"):
            async with build_graph_with_sqlite(str(db)) as app:
                r1 = await app.ainvoke({"user_input": "hola"}, config=config)

        assert r1 is not None
        assert db.exists()


# ---------------------------------------------------------------------------
# run_turn helper
# ---------------------------------------------------------------------------


class TestRunTurn:
    @pytest.mark.asyncio
    async def test_run_turn_basic(self):
        from jarvis.graph.main_graph import build_graph_with_memory, run_turn

        app = build_graph_with_memory()
        with patch("jarvis.graph.nodes._llm_synthesize", return_value="ok"):
            result = await run_turn(app, "hola", thread_id="run-1")
        assert result is not None
        assert "final_response" in result

    @pytest.mark.asyncio
    async def test_run_turn_returns_none_on_exception(self):
        from jarvis.graph.main_graph import run_turn

        bad_app = MagicMock()
        bad_app.ainvoke = AsyncMock(side_effect=RuntimeError("fail"))
        result = await run_turn(bad_app, "anything")
        assert result is None
