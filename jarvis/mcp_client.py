"""JARVIS MCP Client Manager.

Manages connections to MCP servers declared in config/mcp_servers.yaml.
Each server is launched as a subprocess communicating over stdio.

Usage:
    from jarvis.mcp_client import MCPClientManager

    async with MCPClientManager.from_config("config/mcp_servers.yaml") as mgr:
        tools = await mgr.list_all_tools()
        result = await mgr.call_tool("read_file", {"path": "/etc/hostname"})
"""

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

try:
    import yaml

    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False

try:
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    from mcp.types import TextContent

    _MCP_AVAILABLE = True
except ImportError:
    _MCP_AVAILABLE = False


class MCPServerConfig:
    """Configuration for a single MCP server."""

    def __init__(
        self, name: str, command: list[str], enabled: bool = True, env: dict | None = None
    ):
        self.name = name
        self.command = command
        self.enabled = enabled
        self.env = env or {}

    @classmethod
    def from_dict(cls, name: str, cfg: dict) -> "MCPServerConfig":
        return cls(
            name=name,
            command=cfg["command"],
            enabled=cfg.get("enabled", True),
            env=cfg.get("env", {}),
        )


class MCPClientManager:
    """Manages multiple MCP server connections.

    Each active server has a live subprocess + ClientSession.  All sessions
    are established on __aenter__ and torn down on __aexit__.
    """

    def __init__(self, configs: list[MCPServerConfig]):
        self._configs = [c for c in configs if c.enabled]
        self._sessions: dict[str, ClientSession] = {}
        self._tool_index: dict[str, str] = {}  # tool_name → server_name
        self._exit_stack_cleanups: list = []

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_config(cls, config_path: str | Path) -> "MCPClientManager":
        """Load server list from a YAML file."""
        if not _YAML_AVAILABLE:
            raise ImportError("PyYAML required: pip install pyyaml")

        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"MCP config not found: {path}")

        with open(path) as f:
            raw = yaml.safe_load(f)

        servers_raw = raw.get("servers", {})
        configs = [MCPServerConfig.from_dict(name, cfg) for name, cfg in servers_raw.items()]
        return cls(configs)

    # ------------------------------------------------------------------
    # Async context manager
    # ------------------------------------------------------------------

    async def __aenter__(self) -> "MCPClientManager":
        if not _MCP_AVAILABLE:
            raise ImportError("mcp SDK required: pip install mcp")

        for cfg in self._configs:
            try:
                params = StdioServerParameters(
                    command=cfg.command[0], args=cfg.command[1:], env=cfg.env or None
                )
                read, write = await self._open_stdio(params)
                session = ClientSession(read, write)
                await session.__aenter__()
                await session.initialize()
                self._sessions[cfg.name] = session
                logger.info("Connected to MCP server: %s", cfg.name)

                tools_resp = await session.list_tools()
                for tool in tools_resp.tools:
                    self._tool_index[tool.name] = cfg.name

            except Exception:
                logger.exception("Failed to connect to MCP server: %s", cfg.name)

        return self

    async def __aexit__(self, *exc_info) -> None:
        for name, session in list(self._sessions.items()):
            try:
                await session.__aexit__(*exc_info)
            except Exception:
                logger.debug("Error closing session for %s", name)
        self._sessions.clear()
        self._tool_index.clear()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def list_all_tools(self) -> list[dict[str, Any]]:
        """Return merged list of tools from all connected servers."""
        all_tools: list[dict[str, Any]] = []
        for server_name, session in self._sessions.items():
            resp = await session.list_tools()
            for tool in resp.tools:
                all_tools.append(
                    {
                        "name": tool.name,
                        "description": tool.description,
                        "server": server_name,
                        "inputSchema": tool.inputSchema,
                    }
                )
        return all_tools

    async def call_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> Any:
        """Call a tool by name, routing to the correct server.

        Args:
            tool_name:  MCP tool name (e.g. ``"read_file"``).
            arguments:  Parameter dict.

        Returns:
            Parsed response — string if single TextContent, list otherwise.

        Raises:
            KeyError:  Unknown tool name.
            RuntimeError: Server not connected.
        """
        if tool_name not in self._tool_index:
            raise KeyError(f"Unknown tool: {tool_name!r}. Available: {sorted(self._tool_index)}")

        server_name = self._tool_index[tool_name]
        session = self._sessions.get(server_name)
        if session is None:
            raise RuntimeError(f"Server {server_name!r} is not connected")

        resp = await session.call_tool(tool_name, arguments or {})
        contents = resp.content

        if len(contents) == 1 and isinstance(contents[0], TextContent):
            return contents[0].text
        return [c.text if isinstance(c, TextContent) else c for c in contents]

    def list_servers(self) -> list[str]:
        """Names of currently connected servers."""
        return list(self._sessions.keys())

    def find_tool_server(self, tool_name: str) -> str | None:
        """Return server name for the given tool, or None."""
        return self._tool_index.get(tool_name)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    async def _open_stdio(self, params: "StdioServerParameters"):
        """Open stdio streams to an MCP server subprocess.

        Returns (read_stream, write_stream) without managing lifetime —
        __aexit__ on the session handles process teardown.
        """
        cm = stdio_client(params)
        read, write = await cm.__aenter__()
        self._exit_stack_cleanups.append(cm.__aexit__)
        return read, write

    async def _close_all_stdio(self, *exc_info) -> None:
        for cleanup in reversed(self._exit_stack_cleanups):
            try:
                await cleanup(*exc_info)
            except Exception:
                pass
        self._exit_stack_cleanups.clear()
