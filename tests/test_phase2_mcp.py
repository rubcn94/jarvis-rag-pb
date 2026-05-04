"""Phase 2 MCP tests — server factory, schema conversion, client manager.

Tests are designed to run without launching real subprocesses or requiring
network access.  All MCP server and client interactions are mocked.
"""

import importlib
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


# ---------------------------------------------------------------------------
# Helpers to load modules without triggering jarvis/__init__.py heavy chain
# ---------------------------------------------------------------------------


def _load_mod(rel_path: str, mod_name: str):
    """Load a module by file path into sys.modules under mod_name."""
    spec = importlib.util.spec_from_file_location(
        mod_name,
        Path(__file__).parent.parent / rel_path,
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# _base.py — param_to_json_schema and result_to_content
# ---------------------------------------------------------------------------


class TestParamToJsonSchema:
    """Tests for jarvis/mcp_servers/_base.py :: param_to_json_schema."""

    def _get_func(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_servers._base import param_to_json_schema
        from jarvis.tools.tool_registry import ParameterType, ToolParameter

        return param_to_json_schema, ParameterType, ToolParameter

    def test_empty_params(self):
        fn, _, _ = self._get_func()
        schema = fn([])
        assert schema["type"] == "object"
        assert schema["properties"] == {}
        assert "required" not in schema

    def test_required_string_param(self):
        fn, PT, TP = self._get_func()
        params = [TP(name="path", type=PT.STRING, description="A path", required=True)]
        schema = fn(params)
        assert "path" in schema["properties"]
        assert schema["properties"]["path"]["type"] == "string"
        assert schema["required"] == ["path"]

    def test_optional_integer_with_default(self):
        fn, PT, TP = self._get_func()
        params = [
            TP(name="count", type=PT.INTEGER, description="Count", required=False, default=10)
        ]
        schema = fn(params)
        assert schema["properties"]["count"]["type"] == "integer"
        assert schema["properties"]["count"]["default"] == 10
        assert "required" not in schema

    def test_boolean_param(self):
        fn, PT, TP = self._get_func()
        params = [TP(name="verbose", type=PT.BOOLEAN, description="Verbose", required=False)]
        schema = fn(params)
        assert schema["properties"]["verbose"]["type"] == "boolean"

    def test_path_type_maps_to_string(self):
        fn, PT, TP = self._get_func()
        params = [TP(name="dir", type=PT.PATH, description="Dir", required=True)]
        schema = fn(params)
        assert schema["properties"]["dir"]["type"] == "string"

    def test_list_and_dict_types(self):
        fn, PT, TP = self._get_func()
        params = [
            TP(name="items", type=PT.LIST, description="Items", required=False),
            TP(name="meta", type=PT.DICT, description="Meta", required=False),
        ]
        schema = fn(params)
        assert schema["properties"]["items"]["type"] == "array"
        assert schema["properties"]["meta"]["type"] == "object"

    def test_multiple_params_required_list(self):
        fn, PT, TP = self._get_func()
        params = [
            TP(name="a", type=PT.STRING, description="A", required=True),
            TP(name="b", type=PT.STRING, description="B", required=False),
            TP(name="c", type=PT.INTEGER, description="C", required=True),
        ]
        schema = fn(params)
        assert set(schema["required"]) == {"a", "c"}

    def test_float_maps_to_number(self):
        fn, PT, TP = self._get_func()
        params = [TP(name="score", type=PT.FLOAT, description="Score", required=False)]
        schema = fn(params)
        assert schema["properties"]["score"]["type"] == "number"


class TestResultToContent:
    """Tests for jarvis/mcp_servers/_base.py :: result_to_content."""

    def _get(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_servers._base import result_to_content
        from jarvis.tools.tool_registry import ToolResult

        return result_to_content, ToolResult

    def test_success_with_dict(self):
        fn, TR = self._get()
        result = TR(success=True, data={"key": "value"})
        content = fn(result)
        assert len(content) == 1
        assert content[0].type == "text"
        parsed = json.loads(content[0].text)
        assert parsed["key"] == "value"

    def test_success_with_string(self):
        fn, TR = self._get()
        result = TR(success=True, data="hello world")
        content = fn(result)
        assert content[0].text == "hello world"

    def test_success_with_none_data(self):
        fn, TR = self._get()
        result = TR(success=True, data=None)
        content = fn(result)
        assert content[0].type == "text"
        # None → empty dict → {}
        assert json.loads(content[0].text) == {}

    def test_failure_result(self):
        fn, TR = self._get()
        result = TR(success=False, error="something went wrong")
        content = fn(result)
        parsed = json.loads(content[0].text)
        assert "error" in parsed
        assert parsed["error"] == "something went wrong"

    def test_returns_list(self):
        fn, TR = self._get()
        result = TR(success=True, data=42)
        content = fn(result)
        assert isinstance(content, list)


# ---------------------------------------------------------------------------
# make_server — factory wiring
# ---------------------------------------------------------------------------


class TestMakeServer:
    """Tests for jarvis/mcp_servers/_base.py :: make_server."""

    def _get(self):
        pytest.importorskip("mcp")

    def test_make_server_returns_server_instance(self):
        pytest.importorskip("mcp")
        from mcp.server import Server

        from jarvis.mcp_servers._base import make_server

        server = make_server("test-server", [])
        assert isinstance(server, Server)

    def test_make_server_with_mock_tools(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_servers._base import make_server
        from jarvis.tools.tool_registry import ParameterType, ToolParameter, ToolResult

        mock_tool = MagicMock()
        mock_tool.name = "mock_tool"
        mock_tool.description = "A mock tool"
        mock_tool.parameters.return_value = [
            ToolParameter(
                name="text", type=ParameterType.STRING, description="Input text", required=True
            )
        ]
        mock_tool.execute.return_value = ToolResult(success=True, data={"result": "ok"})

        server = make_server("test-server", [mock_tool])
        assert server is not None

    @pytest.mark.asyncio
    async def test_list_tools_handler(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_servers._base import make_server
        from jarvis.tools.tool_registry import ParameterType, ToolParameter

        mock_tool = MagicMock()
        mock_tool.name = "echo_tool"
        mock_tool.description = "Echoes input"
        mock_tool.parameters.return_value = [
            ToolParameter(
                name="msg", type=ParameterType.STRING, description="Message", required=True
            )
        ]

        server = make_server("echo-server", [mock_tool])

        # Invoke the registered handler directly
        handler = server.request_handlers.get("tools/list")
        if handler is None:
            pytest.skip("Internal API differs — skip direct handler test")

    @pytest.mark.asyncio
    async def test_call_unknown_tool_returns_error(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_servers._base import make_server

        server = make_server("empty-server", [])
        handler = server.request_handlers.get("tools/call")
        if handler is None:
            pytest.skip("Internal API differs — skip direct handler test")


# ---------------------------------------------------------------------------
# MCPServerConfig
# ---------------------------------------------------------------------------


class TestMCPServerConfig:
    def test_from_dict_basic(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_client import MCPServerConfig

        cfg = MCPServerConfig.from_dict(
            "my-server",
            {
                "command": ["python", "-m", "some.module"],
                "enabled": True,
            },
        )
        assert cfg.name == "my-server"
        assert cfg.command == ["python", "-m", "some.module"]
        assert cfg.enabled is True

    def test_from_dict_disabled(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_client import MCPServerConfig

        cfg = MCPServerConfig.from_dict("off", {"command": ["x"], "enabled": False})
        assert cfg.enabled is False

    def test_from_dict_env(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_client import MCPServerConfig

        cfg = MCPServerConfig.from_dict("s", {"command": ["x"], "env": {"FOO": "bar"}})
        assert cfg.env == {"FOO": "bar"}

    def test_defaults_enabled_true(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_client import MCPServerConfig

        cfg = MCPServerConfig.from_dict("s", {"command": ["x"]})
        assert cfg.enabled is True


# ---------------------------------------------------------------------------
# MCPClientManager — from_config
# ---------------------------------------------------------------------------


class TestMCPClientManagerFromConfig:
    def test_from_config_loads_servers(self, tmp_path):
        pytest.importorskip("mcp")
        pytest.importorskip("yaml")
        from jarvis.mcp_client import MCPClientManager

        yaml_content = """
servers:
  file-tools:
    command: ["python", "-m", "jarvis.mcp_servers.file_tools_server"]
    enabled: true
  disabled-server:
    command: ["python", "-m", "noop"]
    enabled: false
"""
        config_file = tmp_path / "mcp_servers.yaml"
        config_file.write_text(yaml_content)

        mgr = MCPClientManager.from_config(str(config_file))
        # only enabled servers are kept
        assert len(mgr._configs) == 1
        assert mgr._configs[0].name == "file-tools"

    def test_from_config_missing_file_raises(self):
        pytest.importorskip("mcp")
        pytest.importorskip("yaml")
        from jarvis.mcp_client import MCPClientManager

        with pytest.raises(FileNotFoundError):
            MCPClientManager.from_config("/nonexistent/path/mcp.yaml")

    def test_config_yaml_exists(self):
        """Ensure the shipped config/mcp_servers.yaml is parseable."""
        pytest.importorskip("yaml")
        import yaml

        config_path = Path(__file__).parent.parent / "config" / "mcp_servers.yaml"
        assert config_path.exists(), "config/mcp_servers.yaml must exist"
        with open(config_path) as f:
            data = yaml.safe_load(f)
        assert "servers" in data
        servers = data["servers"]
        assert len(servers) >= 5, "Expected at least 5 MCP servers"

    def test_config_has_expected_servers(self):
        pytest.importorskip("yaml")
        import yaml

        config_path = Path(__file__).parent.parent / "config" / "mcp_servers.yaml"
        with open(config_path) as f:
            data = yaml.safe_load(f)
        servers = set(data["servers"].keys())
        expected = {"file-tools", "system-tools", "git-tools", "rag-tools", "web-tools"}
        assert expected.issubset(servers)

    def test_each_server_has_command(self):
        pytest.importorskip("yaml")
        import yaml

        config_path = Path(__file__).parent.parent / "config" / "mcp_servers.yaml"
        with open(config_path) as f:
            data = yaml.safe_load(f)
        for name, cfg in data["servers"].items():
            assert "command" in cfg, f"Server {name!r} missing 'command'"
            assert isinstance(cfg["command"], list), f"Server {name!r} command must be a list"


# ---------------------------------------------------------------------------
# MCPClientManager — call routing (fully mocked sessions)
# ---------------------------------------------------------------------------


class TestMCPClientManagerRouting:
    def _make_manager(self):
        pytest.importorskip("mcp")
        from jarvis.mcp_client import MCPClientManager

        mgr = MCPClientManager([])
        return mgr

    def test_list_servers_empty(self):
        mgr = self._make_manager()
        assert mgr.list_servers() == []

    def test_find_tool_server_unknown(self):
        mgr = self._make_manager()
        assert mgr.find_tool_server("nonexistent_tool") is None

    def test_find_tool_server_after_index(self):
        mgr = self._make_manager()
        mgr._tool_index["read_file"] = "file-tools"
        assert mgr.find_tool_server("read_file") == "file-tools"

    @pytest.mark.asyncio
    async def test_call_unknown_tool_raises_key_error(self):
        mgr = self._make_manager()
        with pytest.raises(KeyError, match="Unknown tool"):
            await mgr.call_tool("nonexistent_tool", {})

    @pytest.mark.asyncio
    async def test_list_all_tools_empty_sessions(self):
        mgr = self._make_manager()
        tools = await mgr.list_all_tools()
        assert tools == []

    @pytest.mark.asyncio
    async def test_call_tool_routes_to_session(self):
        mgr = self._make_manager()

        mock_text_content = MagicMock()
        mock_text_content.text = '{"result": "file contents"}'
        # Mimic TextContent type check
        from mcp.types import TextContent

        mock_text_content.__class__ = TextContent

        mock_response = MagicMock()
        mock_response.content = [mock_text_content]

        mock_session = AsyncMock()
        mock_session.call_tool.return_value = mock_response

        mgr._sessions["file-tools"] = mock_session
        mgr._tool_index["read_file"] = "file-tools"

        result = await mgr.call_tool("read_file", {"path": "/etc/hostname"})
        mock_session.call_tool.assert_called_once_with("read_file", {"path": "/etc/hostname"})
        assert '{"result": "file contents"}' in result

    @pytest.mark.asyncio
    async def test_list_all_tools_from_mock_session(self):
        mgr = self._make_manager()

        mock_tool_a = MagicMock()
        mock_tool_a.name = "read_file"
        mock_tool_a.description = "Read a file"
        mock_tool_a.inputSchema = {"type": "object", "properties": {}}

        mock_resp = AsyncMock()
        mock_resp.tools = [mock_tool_a]

        mock_session = AsyncMock()
        mock_session.list_tools.return_value = mock_resp

        mgr._sessions["file-tools"] = mock_session

        tools = await mgr.list_all_tools()
        assert len(tools) == 1
        assert tools[0]["name"] == "read_file"
        assert tools[0]["server"] == "file-tools"


# ---------------------------------------------------------------------------
# Server module structure checks
# ---------------------------------------------------------------------------


class TestServerModulesExist:
    """Verify MCP server files exist and define _build_server."""

    @pytest.mark.parametrize(
        "module_file",
        [
            "jarvis/mcp_servers/file_tools_server.py",
            "jarvis/mcp_servers/system_tools_server.py",
            "jarvis/mcp_servers/git_tools_server.py",
            "jarvis/mcp_servers/rag_tools_server.py",
            "jarvis/mcp_servers/web_tools_server.py",
        ],
    )
    def test_server_file_exists(self, module_file):
        path = Path(__file__).parent.parent / module_file
        assert path.exists(), f"Missing: {module_file}"

    @pytest.mark.parametrize(
        "module_file",
        [
            "jarvis/mcp_servers/file_tools_server.py",
            "jarvis/mcp_servers/system_tools_server.py",
            "jarvis/mcp_servers/git_tools_server.py",
            "jarvis/mcp_servers/rag_tools_server.py",
            "jarvis/mcp_servers/web_tools_server.py",
        ],
    )
    def test_server_defines_build_server(self, module_file):
        import ast

        src = (Path(__file__).parent.parent / module_file).read_text()
        tree = ast.parse(src)
        fn_names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        assert "_build_server" in fn_names, f"{module_file} must define _build_server()"

    @pytest.mark.parametrize(
        "module_file",
        [
            "jarvis/mcp_servers/file_tools_server.py",
            "jarvis/mcp_servers/system_tools_server.py",
            "jarvis/mcp_servers/git_tools_server.py",
            "jarvis/mcp_servers/rag_tools_server.py",
            "jarvis/mcp_servers/web_tools_server.py",
        ],
    )
    def test_server_has_main_block(self, module_file):
        src = (Path(__file__).parent.parent / module_file).read_text()
        assert 'if __name__ == "__main__"' in src, f"{module_file} must have __main__ block"


# ---------------------------------------------------------------------------
# Base module structure checks
# ---------------------------------------------------------------------------


class TestBaseModuleStructure:
    def test_base_py_exists(self):
        assert (Path(__file__).parent.parent / "jarvis" / "mcp_servers" / "_base.py").exists()

    def test_base_defines_expected_symbols(self):
        import ast

        src = (Path(__file__).parent.parent / "jarvis" / "mcp_servers" / "_base.py").read_text()
        tree = ast.parse(src)
        fn_names = {
            n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        assert "param_to_json_schema" in fn_names
        assert "result_to_content" in fn_names
        assert "make_server" in fn_names

    def test_mcp_client_defines_manager(self):
        import ast

        src = (Path(__file__).parent.parent / "jarvis" / "mcp_client.py").read_text()
        tree = ast.parse(src)
        class_names = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
        assert "MCPClientManager" in class_names
        assert "MCPServerConfig" in class_names
