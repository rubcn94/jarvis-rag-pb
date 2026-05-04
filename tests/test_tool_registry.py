"""
Test Tool Registry and Execution System.

Tests ToolRegistry, Tool, ToolParameter validation, and security integration.
"""
import sys
import tempfile
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.security import Permission, PermissionLevel, SecurityManager
from jarvis.tools import BaseTool, Tool, ToolParameter, ToolRegistry, ToolResult
from jarvis.tools.tool_registry import ParameterType


def test_tool_parameter_validation():
    """Test parameter validation."""
    print("\n[TEST] ToolParameter Validation")

    # String parameter
    param = ToolParameter("name", ParameterType.STRING, "A name", required=True)

    valid, error = param.validate("test")
    assert valid, "Should accept valid string"
    print("  [OK] String validation works")

    valid, error = param.validate(123)
    assert not valid, "Should reject non-string"
    print("  [OK] String type checking works")

    valid, error = param.validate(None)
    assert not valid, "Should reject None for required param"
    print("  [OK] Required validation works")

    # Integer parameter with default
    param_int = ToolParameter("count", ParameterType.INTEGER, "Count", required=False, default=10)

    valid, error = param_int.validate(None)
    assert valid, "Should accept None with default"
    print("  [OK] Default value works")

    valid, error = param_int.validate(42)
    assert valid, "Should accept integer"
    print("  [OK] Integer validation works")

    # Custom validation
    param_custom = ToolParameter(
        "age",
        ParameterType.INTEGER,
        "Age",
        validation=lambda x: x >= 0 and x <= 120
    )

    valid, error = param_custom.validate(25)
    assert valid, "Should pass custom validation"
    print("  [OK] Custom validation (valid) works")

    valid, error = param_custom.validate(150)
    assert not valid, "Should fail custom validation"
    print("  [OK] Custom validation (invalid) works")

    print("  PASS")


def test_tool_creation():
    """Test Tool creation and validation."""
    print("\n[TEST] Tool Creation")

    def dummy_func(text: str, count: int = 1):
        return ToolResult(success=True, data=f"{text} x {count}")

    tool = Tool(
        name="repeat",
        description="Repeat text",
        function=dummy_func,
        parameters=[
            ToolParameter("text", ParameterType.STRING, "Text to repeat", required=True),
            ToolParameter("count", ParameterType.INTEGER, "Times", required=False, default=1)
        ],
        required_permission=Permission.READ,
        category="text"
    )

    assert tool.name == "repeat"
    assert len(tool.parameters) == 2
    print("  [OK] Tool created successfully")

    # Test parameter validation
    valid, error = tool.validate_parameters({"text": "hello", "count": 3})
    assert valid, "Should validate correct parameters"
    print("  [OK] Parameter validation works")

    valid, error = tool.validate_parameters({"count": 3})
    assert not valid, "Should reject missing required parameter"
    print("  [OK] Required parameter checking works")

    print("  PASS")


def test_tool_execution():
    """Test Tool execution."""
    print("\n[TEST] Tool Execution")

    def add_numbers(a: int, b: int):
        return ToolResult(success=True, data=a + b)

    tool = Tool(
        name="add",
        description="Add two numbers",
        function=add_numbers,
        parameters=[
            ToolParameter("a", ParameterType.INTEGER, "First number", required=True),
            ToolParameter("b", ParameterType.INTEGER, "Second number", required=True)
        ],
        required_permission=Permission.READ,
        category="math"
    )

    # Execute with valid parameters
    result = tool.execute(a=5, b=3)
    assert result.success, "Execution should succeed"
    assert result.data == 8, "Result should be correct"
    assert result.execution_time > 0, "Should measure execution time"
    print(f"  [OK] Execution succeeded: 5 + 3 = {result.data}")

    # Execute with invalid parameters
    result = tool.execute(a="not a number", b=3)
    assert not result.success, "Should fail with invalid parameters"
    assert result.error is not None
    print(f"  [OK] Invalid parameters rejected: {result.error}")

    print("  PASS")


def test_tool_registry_basic():
    """Test basic ToolRegistry operations."""
    print("\n[TEST] ToolRegistry Basic Operations")

    registry = ToolRegistry()

    # Create a simple tool
    def greet(name: str):
        return ToolResult(success=True, data=f"Hello, {name}!")

    tool = Tool(
        name="greet",
        description="Greet someone",
        function=greet,
        parameters=[
            ToolParameter("name", ParameterType.STRING, "Name", required=True)
        ],
        required_permission=Permission.READ,
        category="social"
    )

    # Register tool
    registry.register_tool(tool)
    assert "greet" in registry.list_tools()
    print("  [OK] Tool registered successfully")

    # Get tool
    retrieved = registry.get_tool("greet")
    assert retrieved is not None
    assert retrieved.name == "greet"
    print("  [OK] Tool retrieved successfully")

    # List by category
    social_tools = registry.list_tools(category="social")
    assert "greet" in social_tools
    print("  [OK] Category filtering works")

    # Unregister tool
    registry.unregister_tool("greet")
    assert "greet" not in registry.list_tools()
    print("  [OK] Tool unregistered successfully")

    print("  PASS")


def test_tool_registry_execution():
    """Test ToolRegistry execution with security."""
    print("\n[TEST] ToolRegistry Execution")

    security_mgr = SecurityManager(
        permission_level=PermissionLevel.NORMAL,
        use_persistent_audit=False
    )
    registry = ToolRegistry(security_manager=security_mgr)

    # Register a READ permission tool
    def read_tool(text: str):
        return ToolResult(success=True, data=f"Read: {text}")

    tool_read = Tool(
        name="read_data",
        description="Read data",
        function=read_tool,
        parameters=[
            ToolParameter("text", ParameterType.STRING, "Text", required=True)
        ],
        required_permission=Permission.READ,
        category="data"
    )
    registry.register_tool(tool_read)

    # Execute with sufficient permissions (NORMAL has READ)
    result = registry.execute_tool("read_data", text="test")
    assert result.success, "Should execute with sufficient permissions"
    assert result.data == "Read: test"
    print("  [OK] Execution with sufficient permissions works")

    # Register a SYSTEM permission tool
    def system_tool():
        return ToolResult(success=True, data="System operation")

    tool_system = Tool(
        name="system_op",
        description="System operation",
        function=system_tool,
        parameters=[],
        required_permission=Permission.SYSTEM,
        category="system",
        dangerous=True
    )
    registry.register_tool(tool_system)

    # Try to execute without sufficient permissions (NORMAL doesn't have SYSTEM)
    result = registry.execute_tool("system_op")
    assert not result.success, "Should fail without sufficient permissions"
    assert "Insufficient permissions" in result.error
    print(f"  [OK] Permission check works: {result.error}")

    print("  PASS")


def test_tool_registry_search():
    """Test tool search functionality."""
    print("\n[TEST] ToolRegistry Search")

    registry = ToolRegistry()

    # Register multiple tools
    tools_to_register = [
        ("file_read", "Read a file", "file"),
        ("file_write", "Write to a file", "file"),
        ("text_search", "Search text", "text"),
        ("system_info", "Get system information", "system")
    ]

    for name, desc, category in tools_to_register:
        def dummy_func():
            return ToolResult(success=True)

        tool = Tool(
            name=name,
            description=desc,
            function=dummy_func,
            parameters=[],
            required_permission=Permission.READ,
            category=category
        )
        registry.register_tool(tool)

    # Search by name
    results = registry.search_tools("file")
    assert len(results) == 2
    assert "file_read" in results
    assert "file_write" in results
    print(f"  [OK] Name search works: found {len(results)} tools")

    # Search by description
    results = registry.search_tools("search")
    assert "text_search" in results
    print("  [OK] Description search works")

    # Search by category
    results = registry.search_tools("system")
    assert "system_info" in results
    print("  [OK] Category search works")

    print("  PASS")


def test_tool_registry_stats():
    """Test registry statistics."""
    print("\n[TEST] ToolRegistry Statistics")

    registry = ToolRegistry()

    # Register tools in different categories
    for i in range(3):
        def dummy():
            return ToolResult(success=True)

        tool = Tool(
            name=f"tool_{i}",
            description=f"Tool {i}",
            function=dummy,
            parameters=[],
            required_permission=Permission.READ,
            category="test" if i < 2 else "other"
        )
        registry.register_tool(tool)

    stats = registry.get_stats()

    assert stats['total_tools'] == 3
    assert stats['categories'] == 2
    assert stats['tools_by_category']['test'] == 2
    assert stats['tools_by_category']['other'] == 1
    print(f"  [OK] Stats: {stats['total_tools']} tools, {stats['categories']} categories")

    print("  PASS")


def test_base_tool():
    """Test BaseTool abstract class."""
    print("\n[TEST] BaseTool")

    class ExampleTool(BaseTool):
        @property
        def name(self) -> str:
            return "example"

        @property
        def description(self) -> str:
            return "Example tool"

        @property
        def category(self) -> str:
            return "test"

        def parameters(self):
            return [
                ToolParameter("input", ParameterType.STRING, "Input text", required=True)
            ]

        def execute(self, **kwargs):
            input_text = kwargs.get('input', '')
            return self.format_success(data=f"Processed: {input_text}")

    # Create instance
    example = ExampleTool()
    assert example.name == "example"
    print("  [OK] BaseTool instantiated")

    # Convert to Tool
    tool = example.to_tool()
    assert tool.name == "example"
    assert len(tool.parameters) == 1
    print("  [OK] Converted to Tool")

    # Execute
    result = tool.execute(input="test")
    assert result.success
    assert "Processed: test" in result.data
    print(f"  [OK] Execution works: {result.data}")

    print("  PASS")


def test_tool_with_path_parameter():
    """Test tool with PATH parameter type."""
    print("\n[TEST] Tool with PATH Parameter")

    temp_dir = Path(tempfile.mkdtemp())

    try:
        # Create test file
        test_file = temp_dir / "test.txt"
        test_file.write_text("test content")

        def read_file(path: str):
            p = Path(path)
            if not p.exists():
                return ToolResult(success=False, error="File not found")
            content = p.read_text()
            return ToolResult(success=True, data=content)

        tool = Tool(
            name="read_file",
            description="Read file",
            function=read_file,
            parameters=[
                ToolParameter("path", ParameterType.PATH, "File path", required=True)
            ],
            required_permission=Permission.READ,
            category="file"
        )

        # Execute with valid path
        result = tool.execute(path=str(test_file))
        assert result.success
        assert result.data == "test content"
        print(f"  [OK] Path parameter works: read {len(result.data)} bytes")

        print("  PASS")

    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def run_all_tests():
    """Run all tool registry tests."""
    print("="*80)
    print("TOOL REGISTRY SYSTEM TESTS")
    print("="*80)

    tests = [
        test_tool_parameter_validation,
        test_tool_creation,
        test_tool_execution,
        test_tool_registry_basic,
        test_tool_registry_execution,
        test_tool_registry_search,
        test_tool_registry_stats,
        test_base_tool,
        test_tool_with_path_parameter,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            failed += 1
            print(f"  FAIL: {e}")
        except Exception as e:
            failed += 1
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "="*80)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*80)

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
