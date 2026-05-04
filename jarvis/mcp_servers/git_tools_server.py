"""MCP server: git-tools.

Exposes: git_status, git_commit, git_update.

Run as:
    python -m jarvis.mcp_servers.git_tools_server
"""

import asyncio
import logging
import sys

from mcp.server.stdio import stdio_server

from jarvis.mcp_servers._base import make_server
from jarvis.tools.builtin.git_tools import GitCommitTool, GitStatusTool, GitUpdateTool

logging.basicConfig(level=logging.WARNING, stream=sys.stderr)


def _build_server():
    return make_server(
        "jarvis-git-tools",
        [
            GitStatusTool(),
            GitCommitTool(),
            GitUpdateTool(),
        ],
    )


async def _main():
    server = _build_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(_main())
