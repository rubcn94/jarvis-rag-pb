"""JARVIS main LangGraph — Phase 3.

Replaces multi_agent_system.py with a proper directed state graph:

    nlu → router → ┬→ rag       ─┐
                   ├→ tools      ─┤→ synthesize → END
                   ├→ sub_agent ─┘
                   └→ direct   ──┘

Features:
  - SQLite checkpointing for persistent multi-turn conversations
  - In-memory saver for testing / ephemeral sessions
  - Async streaming via app.astream()
  - Thread-level isolation via config["configurable"]["thread_id"]
"""

import logging
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from jarvis.graph.nodes import (
    nlu_node,
    rag_node,
    route_logic,
    router_node,
    synthesize_node,
    tools_node,
)
from jarvis.graph.state import JarvisState
from jarvis.graph.sub_agents import sub_agent_node

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Graph factory
# ---------------------------------------------------------------------------


def _add_nodes_and_edges(g: StateGraph) -> None:
    """Wire all nodes and edges into `g` (shared logic for both builders)."""
    g.add_node("nlu", nlu_node)
    g.add_node("router", router_node)
    g.add_node("rag", rag_node)
    g.add_node("tools", tools_node)
    g.add_node("sub_agent", sub_agent_node)
    g.add_node("synthesize", synthesize_node)

    g.set_entry_point("nlu")
    g.add_edge("nlu", "router")

    g.add_conditional_edges(
        "router",
        route_logic,
        {
            "rag": "rag",
            "tools": "tools",
            "sub_agent": "sub_agent",
            "direct": "synthesize",
        },
    )

    g.add_edge("rag", "synthesize")
    g.add_edge("tools", "synthesize")
    g.add_edge("sub_agent", "synthesize")
    g.add_edge("synthesize", END)


def build_graph(checkpointer=None):
    """Build and compile the JARVIS main graph.

    Args:
        checkpointer: Optional LangGraph checkpointer.  When None the graph
                      is stateless (no memory between calls).

    Returns:
        Compiled LangGraph application.
    """
    g = StateGraph(JarvisState)
    _add_nodes_and_edges(g)
    return g.compile(checkpointer=checkpointer)


def build_graph_with_memory():
    """Build graph with in-memory checkpointing (testing / single-process)."""
    return build_graph(checkpointer=MemorySaver())


def build_graph_with_sqlite(db_path: str | Path = "./jarvis_state.db"):
    """Build graph with async SQLite-backed persistent checkpointing.

    Returns a *factory* coroutine: use it as an async context manager.

    Example::

        async with build_graph_with_sqlite("./jarvis.db") as app:
            result = await app.ainvoke({"user_input": "hola"}, config=...)

    Args:
        db_path: Path to the SQLite database file.
    """
    from contextlib import asynccontextmanager

    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    @asynccontextmanager
    async def _ctx():
        async with AsyncSqliteSaver.from_conn_string(str(db_path)) as saver:
            yield build_graph(checkpointer=saver)

    return _ctx()


# ---------------------------------------------------------------------------
# Convenience async runner
# ---------------------------------------------------------------------------


async def run_turn(
    app,
    user_input: str,
    thread_id: str = "default",
    *,
    stream: bool = False,
) -> dict[str, Any] | None:
    """Run one conversation turn through the compiled graph.

    Args:
        app:        Compiled LangGraph application (from build_graph_*).
        user_input: The user's message.
        thread_id:  Session identifier for multi-turn memory.
        stream:     If True, print token-level chunks to stdout.

    Returns:
        Final state dict after the turn completes, or None on error.
    """
    config: dict[str, Any] = {"configurable": {"thread_id": thread_id}}
    initial_state: JarvisState = {"user_input": user_input}  # type: ignore[typeddict-item]

    try:
        if stream:
            final: dict[str, Any] = {}
            async for chunk in app.astream(initial_state, config=config):
                for node_name, node_output in chunk.items():
                    logger.debug("Node %r output: %s", node_name, list(node_output.keys()))
                    final.update(node_output)
                    if "final_response" in node_output:
                        print(f"\n[{node_name}] {node_output['final_response']}", flush=True)
            return final
        else:
            return await app.ainvoke(initial_state, config=config)
    except Exception:
        logger.exception("run_turn failed for input %r", user_input[:60])
        return None
