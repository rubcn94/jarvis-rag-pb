"""MCP tools endpoints: list and call tools via MCPClientManager."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from api.schemas import ToolCallRequest, ToolCallResponse, ToolInfo, ToolsResponse

router = APIRouter(prefix="/tools", tags=["tools"])


def _get_registry():
    """Lightweight direct registry without MCP overhead (no subprocess)."""
    from jarvis.tools import ToolRegistry
    return ToolRegistry()


@router.get("", response_model=ToolsResponse)
async def list_tools():
    """List all registered tools and MCP servers."""
    try:
        registry = _get_registry()
        tools = []
        for name in registry.list_tools():
            info = registry.get_tool_info(name)
            if info:
                tools.append(ToolInfo(
                    name=info["name"],
                    description=info["description"],
                    server=info["category"],
                    inputSchema={
                        "type": "object",
                        "properties": {
                            p["name"]: {"type": p["type"], "description": p["description"]}
                            for p in info["parameters"]
                        },
                    },
                ))
        return ToolsResponse(tools=tools, servers=registry.list_categories())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/call", response_model=ToolCallResponse)
async def call_tool(req: ToolCallRequest):
    """Execute a registered tool by name."""
    try:
        registry = _get_registry()
        result = registry.execute_tool(req.tool_name, skip_security=False, **req.arguments)
        return ToolCallResponse(
            result=result.data,
            tool_name=req.tool_name,
            success=result.success,
            error=result.error,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
