"""JARVIS LangGraph orchestration — Phase 3.

Entry points:
    from jarvis.graph.main_graph import build_graph, build_graph_with_memory
    from jarvis.graph.state import JarvisState

Run a turn:
    app = build_graph_with_memory()
    config = {"configurable": {"thread_id": "session-1"}}
    result = await app.ainvoke({"user_input": "hello"}, config=config)
"""
