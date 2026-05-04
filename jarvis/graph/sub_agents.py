"""Specialized sub-agent graphs for JARVIS — Phase 3.3.

Each sub-agent is a compiled LangGraph that can be invoked as a node inside
the main graph or independently for testing.

Available sub-agents:
  build_researcher_graph()  — web search + RAG + synthesis
  build_coder_graph()       — git tools + file tools + LLM coding
  build_scheduler_graph()   — calendar + email + reminders
"""

import logging
from typing import Any

from langgraph.graph import END, StateGraph

from jarvis.graph.state import JarvisState

logger = logging.getLogger(__name__)

try:
    from rag_pipeline import RAGPipeline
except Exception:
    RAGPipeline = None  # type: ignore[assignment,misc]

try:
    from jarvis.tools.builtin.web_browser_tool import WebBrowserTool
except Exception:
    WebBrowserTool = None  # type: ignore[assignment,misc]

try:
    from jarvis.tools.builtin.git_tools import GitStatusTool
except Exception:
    GitStatusTool = None  # type: ignore[assignment,misc]

try:
    from jarvis.tools.builtin.calendar_tool import CalendarTool
except Exception:
    CalendarTool = None  # type: ignore[assignment,misc]


# ---------------------------------------------------------------------------
# Researcher sub-agent
# ---------------------------------------------------------------------------


async def _research_gather(state: JarvisState) -> dict[str, Any]:
    """Gather information: try RAG first, then web if available."""
    query = state.get("user_input", "")
    rag_results: list[dict] = []
    tool_results: list[dict] = []

    # RAG query
    try:
        if RAGPipeline is None:
            raise ImportError("RAGPipeline not available")
        pipeline = RAGPipeline()
        raw = pipeline.query(query, top_k=5)
        rag_results = [
            {"content": r.get("content", ""), "score": r.get("score", 0.0)}
            for r in (raw if isinstance(raw, list) else [])
        ]
    except Exception as exc:
        logger.debug("Researcher RAG error: %s", exc)

    # Web browser tool (best-effort)
    try:
        if WebBrowserTool is None:
            raise ImportError("WebBrowserTool not available")
        browser = WebBrowserTool()
        result = browser.execute(url=f"https://www.google.com/search?q={query}")
        if result.success:
            tool_results.append({"tool": "web_browser", "data": str(result.data)[:500]})
    except Exception as exc:
        logger.debug("Researcher web error: %s", exc)

    return {"rag_results": rag_results, "tool_results": tool_results}


async def _research_synthesize(state: JarvisState) -> dict[str, Any]:
    """Synthesize research findings into a coherent response."""
    from jarvis.graph.nodes import synthesize_node

    return await synthesize_node(state)


def build_researcher_graph():
    """Build and compile the researcher sub-agent graph."""
    g = StateGraph(JarvisState)
    g.add_node("gather", _research_gather)
    g.add_node("synthesize", _research_synthesize)
    g.set_entry_point("gather")
    g.add_edge("gather", "synthesize")
    g.add_edge("synthesize", END)
    return g.compile()


# ---------------------------------------------------------------------------
# Coder sub-agent
# ---------------------------------------------------------------------------


async def _coder_inspect(state: JarvisState) -> dict[str, Any]:
    """Inspect repo state: git status + read relevant files."""
    tool_results: list[dict] = []

    try:
        if GitStatusTool is None:
            raise ImportError("GitStatusTool not available")
        status = GitStatusTool().execute()
        tool_results.append({"tool": "git_status", "success": status.success, "data": status.data})
    except Exception as exc:
        logger.debug("Coder git_status error: %s", exc)

    return {"tool_results": tool_results}


async def _coder_synthesize(state: JarvisState) -> dict[str, Any]:
    """Generate code or instructions based on context."""
    from jarvis.graph.nodes import synthesize_node

    return await synthesize_node(state)


def build_coder_graph():
    """Build and compile the coder sub-agent graph."""
    g = StateGraph(JarvisState)
    g.add_node("inspect", _coder_inspect)
    g.add_node("synthesize", _coder_synthesize)
    g.set_entry_point("inspect")
    g.add_edge("inspect", "synthesize")
    g.add_edge("synthesize", END)
    return g.compile()


# ---------------------------------------------------------------------------
# Scheduler sub-agent
# ---------------------------------------------------------------------------


async def _scheduler_check(state: JarvisState) -> dict[str, Any]:
    """Check calendar / reminder context."""
    tool_results: list[dict] = []

    try:
        if CalendarTool is None:
            raise ImportError("CalendarTool not available")
        cal = CalendarTool()
        result = cal.execute(action="list")
        tool_results.append({"tool": "calendar", "success": result.success, "data": result.data})
    except Exception as exc:
        logger.debug("Scheduler calendar error: %s", exc)

    return {"tool_results": tool_results}


async def _scheduler_synthesize(state: JarvisState) -> dict[str, Any]:
    """Synthesize scheduling response."""
    from jarvis.graph.nodes import synthesize_node

    return await synthesize_node(state)


def build_scheduler_graph():
    """Build and compile the scheduler sub-agent graph."""
    g = StateGraph(JarvisState)
    g.add_node("check", _scheduler_check)
    g.add_node("synthesize", _scheduler_synthesize)
    g.set_entry_point("check")
    g.add_edge("check", "synthesize")
    g.add_edge("synthesize", END)
    return g.compile()


# ---------------------------------------------------------------------------
# Sub-agent dispatcher node (used by main graph)
# ---------------------------------------------------------------------------

_SUB_AGENT_BUILDERS = {
    "researcher": build_researcher_graph,
    "coder": build_coder_graph,
    "scheduler": build_scheduler_graph,
}


async def sub_agent_node(state: JarvisState) -> dict[str, Any]:
    """Dispatch to the appropriate sub-agent graph and merge results."""
    agent_name = state.get("sub_agent", "researcher")
    builder = _SUB_AGENT_BUILDERS.get(agent_name)
    if builder is None:
        return {
            "error": f"Unknown sub-agent: {agent_name}",
            "final_response": f"Sub-agent {agent_name!r} not found.",
        }

    try:
        sub_app = builder()
        result = await sub_app.ainvoke(dict(state))
        # Merge relevant keys back
        return {
            k: result[k]
            for k in (
                "final_response",
                "rag_results",
                "tool_results",
                "conversation_history",
                "error",
            )
            if k in result
        }
    except Exception as exc:
        logger.exception("Sub-agent %r failed", agent_name)
        return {"error": str(exc), "final_response": f"Sub-agent error: {exc}"}
