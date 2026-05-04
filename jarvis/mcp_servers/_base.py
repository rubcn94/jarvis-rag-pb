"""Shared utilities for JARVIS MCP servers.

Provides:
  - param_to_json_schema: convert ToolParameter list → JSON Schema dict
  - result_to_content: convert ToolResult → list[TextContent]
  - make_server: factory that wires a list of BaseTool instances into an MCP Server
"""

import json
import logging
from typing import Any

from mcp.server import Server
from mcp.types import TextContent, Tool

from jarvis.tools.base_tool import BaseTool
from jarvis.tools.tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

_TYPE_MAP: dict[ParameterType, str] = {
    ParameterType.STRING: "string",
    ParameterType.INTEGER: "integer",
    ParameterType.FLOAT: "number",
    ParameterType.BOOLEAN: "boolean",
    ParameterType.PATH: "string",
    ParameterType.LIST: "array",
    ParameterType.DICT: "object",
}


def param_to_json_schema(params: list[ToolParameter]) -> dict[str, Any]:
    """Convert a list of ToolParameter to a JSON Schema properties dict.

    Returns the full inputSchema dict expected by mcp.types.Tool.
    """
    properties: dict[str, Any] = {}
    required: list[str] = []

    for p in params:
        prop: dict[str, Any] = {
            "type": _TYPE_MAP.get(p.type, "string"),
            "description": p.description,
        }
        if p.default is not None:
            prop["default"] = p.default
        properties[p.name] = prop
        if p.required:
            required.append(p.name)

    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def result_to_content(result: ToolResult) -> list[TextContent]:
    """Convert a ToolResult to a list of MCP TextContent items."""
    if result.success:
        payload = result.data if result.data is not None else {}
        if isinstance(payload, str):
            text = payload
        else:
            text = json.dumps(payload, ensure_ascii=False, default=str)
    else:
        text = json.dumps({"error": result.error}, ensure_ascii=False)

    return [TextContent(type="text", text=text)]


def make_server(name: str, tools: list[BaseTool]) -> Server:
    """Build an MCP Server from a list of BaseTool instances.

    Each tool's `name`, `description`, and `parameters()` are used to expose
    an MCP Tool.  Calls are dispatched back to `tool.execute(**kwargs)`.

    Args:
        name:  Server name string (shown in MCP negotiation).
        tools: Instantiated BaseTool objects to expose.

    Returns:
        A configured mcp.server.Server (not yet running).
    """
    server = Server(name)
    tool_map: dict[str, BaseTool] = {t.name: t for t in tools}

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            Tool(
                name=t.name,
                description=t.description,
                inputSchema=param_to_json_schema(t.parameters()),
            )
            for t in tools
        ]

    @server.call_tool()
    async def call_tool(tool_name: str, arguments: dict[str, Any]) -> list[TextContent]:
        if tool_name not in tool_map:
            return [
                TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {tool_name}"}))
            ]
        tool = tool_map[tool_name]
        try:
            result: ToolResult = tool.execute(**arguments)
        except Exception as exc:
            logger.exception("Tool %s raised unexpectedly", tool_name)
            result = ToolResult(success=False, error=str(exc))
        return result_to_content(result)

    return server
