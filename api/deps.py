"""FastAPI dependency injection — shared singletons."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_graph_app = None


def get_graph_app():
    """Return the compiled LangGraph app (singleton, in-memory saver)."""
    global _graph_app
    if _graph_app is None:
        from jarvis.graph.main_graph import build_graph_with_memory
        _graph_app = build_graph_with_memory()
        logger.info("LangGraph app initialised (in-memory saver)")
    return _graph_app
