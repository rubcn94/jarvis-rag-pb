"""MCP server: web-tools.

Exposes: web_browser, send_email, calendar_event, take_screenshot.

Run as:
    python -m jarvis.mcp_servers.web_tools_server
"""

import asyncio
import logging
import sys

from mcp.server.stdio import stdio_server

from jarvis.mcp_servers._base import make_server
from jarvis.tools.builtin.calendar_tool import CalendarTool
from jarvis.tools.builtin.email_tool import EmailTool
from jarvis.tools.builtin.screenshot_tool import ScreenshotTool
from jarvis.tools.builtin.web_browser_tool import WebBrowserTool

logging.basicConfig(level=logging.WARNING, stream=sys.stderr)


def _build_server():
    return make_server(
        "jarvis-web-tools",
        [
            WebBrowserTool(),
            EmailTool(),
            CalendarTool(),
            ScreenshotTool(),
        ],
    )


async def _main():
    server = _build_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(_main())
