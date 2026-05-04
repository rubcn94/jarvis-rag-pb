"""MCP server: file-tools.

Exposes: read_file, list_directory, get_file_info, find_directory.

Run as:
    python -m jarvis.mcp_servers.file_tools_server
"""

import asyncio
import logging
import sys

from mcp.server.stdio import stdio_server

from jarvis.mcp_servers._base import make_server
from jarvis.tools.builtin.directory_search_tool import FindDirectoryTool
from jarvis.tools.builtin.file_tools import GetFileInfoTool, ListDirectoryTool, ReadFileTool

logging.basicConfig(level=logging.WARNING, stream=sys.stderr)


def _build_server():
    return make_server(
        "jarvis-file-tools",
        [
            ReadFileTool(),
            ListDirectoryTool(),
            GetFileInfoTool(),
            FindDirectoryTool(),
        ],
    )


async def _main():
    server = _build_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(_main())
