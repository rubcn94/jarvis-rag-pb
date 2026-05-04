"""MCP server: system-tools.

Exposes: system_info, process_list, get_process_info.

Run as:
    python -m jarvis.mcp_servers.system_tools_server
"""

import asyncio
import logging
import sys

from mcp.server.stdio import stdio_server

from jarvis.mcp_servers._base import make_server
from jarvis.tools.builtin.system_tools import GetProcessInfoTool, ProcessListTool, SystemInfoTool

logging.basicConfig(level=logging.WARNING, stream=sys.stderr)


def _build_server():
    return make_server(
        "jarvis-system-tools",
        [
            SystemInfoTool(),
            ProcessListTool(),
            GetProcessInfoTool(),
        ],
    )


async def _main():
    server = _build_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(_main())
