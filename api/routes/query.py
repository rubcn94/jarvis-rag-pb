"""POST /query and WS /query/stream endpoint."""
from __future__ import annotations

import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.schemas import QueryRequest, QueryResponse

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def query(req: QueryRequest):
    """Run one conversation turn through the LangGraph pipeline."""
    from api.deps import get_graph_app
    from jarvis.graph.main_graph import run_turn
    from jarvis.observability.metrics import QueryMetrics, get_collector

    app = get_graph_app()
    t0 = time.monotonic()
    success = True
    error_msg = None
    result: dict = {}

    try:
        result = await run_turn(app, req.text, thread_id=req.thread_id) or {}
    except Exception as exc:
        success = False
        error_msg = str(exc)
        raise
    finally:
        latency_ms = (time.monotonic() - t0) * 1000
        get_collector().record(QueryMetrics(
            query=req.text,
            route=result.get("route"),
            latency_ms=latency_ms,
            success=success,
            error=error_msg,
        ))

    return QueryResponse(
        response=result.get("final_response", ""),
        intent=result.get("intent"),
        route=result.get("route"),
        thread_id=req.thread_id,
        latency_ms=(time.monotonic() - t0) * 1000,
    )


@router.websocket("/stream")
async def stream_query(websocket: WebSocket):
    """WebSocket streaming: sends JSON chunks as each node completes."""
    await websocket.accept()
    from api.deps import get_graph_app
    app = get_graph_app()

    try:
        while True:
            data = await websocket.receive_json()
            text = data.get("text", "")
            thread_id = data.get("thread_id", "default")

            config = {"configurable": {"thread_id": thread_id}}
            async for chunk in app.astream({"user_input": text}, config=config):
                for node_name, node_output in chunk.items():
                    await websocket.send_json({
                        "node": node_name,
                        "data": {
                            k: v for k, v in node_output.items()
                            if isinstance(v, (str, int, float, bool, list, dict, type(None)))
                        },
                    })
            await websocket.send_json({"node": "__end__", "data": {}})

    except WebSocketDisconnect:
        pass
