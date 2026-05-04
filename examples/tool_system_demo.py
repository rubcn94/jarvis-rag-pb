"""
JARVIS Tool System - Complete Integration Example

Demonstrates the full tool execution system with:
- Tool Registry
- Built-in tools (file, system, search)
- Security integration
- Parameter validation
- Error handling
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.security import PermissionLevel, SecurityManager
from jarvis.tools import ToolRegistry, ToolResult
from jarvis.tools.builtin import (
    GetFileInfoTool,
    GetProcessInfoTool,
    HybridSearchTool,
    ListDirectoryTool,
    ProcessListTool,
    ReadFileTool,
    SearchContentTool,
    SearchFilesTool,
    SystemInfoTool,
)


def print_section(title: str):
    """Print section header."""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)


def print_result(result: ToolResult, show_data: bool = True):
    """Print tool result."""
    if result.success:
        print(f"[OK] SUCCESS (execution time: {result.execution_time:.3f}s)")
        if show_data and result.data:
            print(f"\nData: {result.data}")
        if result.metadata:
            print(f"\nMetadata: {result.metadata}")
    else:
        print(f"[FAIL] FAILED: {result.error}")
        print(f"       (execution time: {result.execution_time:.3f}s)")


def demo_file_tools(registry: ToolRegistry):
    """Demonstrate file operation tools."""
    print_section("FILE TOOLS DEMO")

    # 1. Get file info
    print("\n[1] Get file info for README.md:")
    result = registry.execute_tool("get_file_info", path="README.md")
    print_result(result)

    # 2. List directory
    print("\n[2] List Python files in current directory:")
    result = registry.execute_tool(
        "list_directory",
        path=".",
        pattern="*.py",
        recursive=False
    )
    if result.success:
        print(f"[OK] Found {len(result.data)} files")
        print(f"     Metadata: {result.metadata}")
    else:
        print_result(result, show_data=False)

    # 3. Read file (limited)
    print("\n[3] Read first 500 bytes of requirements.txt:")
    result = registry.execute_tool(
        "read_file",
        path="requirements.txt",
        max_bytes=500
    )
    if result.success:
        print(f"[OK] Read {result.metadata['bytes_read']} bytes")
        print(f"   Truncated: {result.metadata['truncated']}")
        print(f"\nFirst 200 chars:\n{result.data[:200]}...")
    else:
        print_result(result, show_data=False)


def demo_system_tools(registry: ToolRegistry):
    """Demonstrate system information tools."""
    print_section("SYSTEM TOOLS DEMO")

    # 1. System info (basic)
    print("\n[1] System info (basic):")
    result = registry.execute_tool("system_info", detail_level="basic")
    if result.success:
        print(f"[OK] System: {result.data['platform']['system']}")
        print(f"   Machine: {result.data['platform']['machine']}")
        print(f"   Python: {result.data['platform']['python_version']}")
    else:
        print_result(result, show_data=False)

    # 2. System info (detailed)
    print("\n[2] System info (detailed):")
    result = registry.execute_tool("system_info", detail_level="detailed")
    if result.success:
        print(f"[OK] CPU cores: {result.data['cpu']['logical_cores']}")
        print(f"   CPU usage: {result.data['cpu']['usage_percent']}%")
        print(f"   Memory: {result.data['memory']['used_gb']:.2f} GB / {result.data['memory']['total_gb']:.2f} GB ({result.data['memory']['percent_used']}%)")
        print(f"   Disk: {result.data['disk']['used_gb']:.2f} GB / {result.data['disk']['total_gb']:.2f} GB ({result.data['disk']['percent_used']}%)")
    else:
        print_result(result, show_data=False)

    # 3. List processes (top 5 by CPU)
    print("\n[3] Top 5 processes by CPU usage:")
    result = registry.execute_tool(
        "list_processes",
        sort_by="cpu",
        limit=5
    )
    if result.success:
        print(f"[OK] Total processes: {result.metadata['total_processes']}")
        print(f"\n{'PID':<8} {'Name':<30} {'CPU %':<8} {'Memory %':<10} {'Status'}")
        print("-" * 70)
        for proc in result.data:
            print(f"{proc['pid']:<8} {proc['name']:<30} {proc['cpu_percent']:<8} {proc['memory_percent']:<10.2f} {proc['status']}")
    else:
        print_result(result, show_data=False)

    # 4. Get process info (current process)
    print("\n[4] Current process info:")
    import os
    current_pid = os.getpid()
    result = registry.execute_tool("get_process_info", pid=current_pid)
    if result.success:
        print(f"[OK] PID: {result.data['pid']}")
        print(f"   Name: {result.data['name']}")
        print(f"   Status: {result.data['status']}")
        print(f"   Memory: {result.data['memory_mb']} MB")
        print(f"   Threads: {result.data['num_threads']}")
    else:
        print_result(result, show_data=False)


def demo_search_tools(registry: ToolRegistry):
    """Demonstrate search tools."""
    print_section("SEARCH TOOLS DEMO")

    # 1. Search files by name
    print("\n[1] Search for Python files containing 'test':")
    result = registry.execute_tool(
        "search_files",
        query="test",
        extensions=[".py"],
        max_results=10
    )
    if result.success:
        print(f"[OK] Found {len(result.data)} files")
        for file in result.data[:3]:  # Show first 3
            print(f"   - {file['name']} ({file['size_human']})")
        if len(result.data) > 3:
            print(f"   ... and {len(result.data) - 3} more")
    else:
        print_result(result, show_data=False)

    # 2. Search content
    print("\n[2] Search for 'import logging' in Python files:")
    result = registry.execute_tool(
        "search_content",
        pattern="import logging",
        extensions=[".py"],
        max_results=5
    )
    if result.success:
        print(f"[OK] Found {len(result.data)} matches")
        for match in result.data[:3]:  # Show first 3
            print(f"   - {Path(match['file']).name}:{match['line']}")
        if len(result.data) > 3:
            print(f"   ... and {len(result.data) - 3} more")
    else:
        print_result(result, show_data=False)

    # 3. Hybrid search
    print("\n[3] Hybrid search for 'security':")
    result = registry.execute_tool(
        "hybrid_search",
        query="security",
        extensions=[".py", ".md"],
        max_results=10
    )
    if result.success:
        print(f"[OK] Total results: {result.metadata['total_results']}")
        print(f"   File matches: {result.metadata['file_matches_count']}")
        print(f"   Content matches: {result.metadata['content_matches_count']}")
    else:
        print_result(result, show_data=False)


def demo_registry_features(registry: ToolRegistry):
    """Demonstrate registry features."""
    print_section("REGISTRY FEATURES DEMO")

    # 1. List all tools
    print("\n[1] List all registered tools:")
    tools = registry.list_tools()
    print(f"[OK] Total tools: {len(tools)}")
    for tool_name in sorted(tools):
        print(f"   - {tool_name}")

    # 2. List categories
    print("\n[2] Tool categories:")
    categories = registry.list_categories()
    for category in sorted(categories):
        tools_in_cat = registry.list_tools(category=category)
        print(f"   - {category}: {len(tools_in_cat)} tools")

    # 3. Search tools
    print("\n[3] Search tools by keyword 'file':")
    matches = registry.search_tools("file")
    print(f"[OK] Found {len(matches)} tools:")
    for tool_name in matches:
        print(f"   - {tool_name}")

    # 4. Get tool info
    print("\n[4] Get info for 'read_file' tool:")
    info = registry.get_tool_info("read_file")
    if info:
        print(f"[OK] Name: {info['name']}")
        print(f"   Description: {info['description']}")
        print(f"   Category: {info['category']}")
        print(f"   Permission: {info['required_permission']}")
        print("   Parameters:")
        for param in info['parameters']:
            required = "REQUIRED" if param['required'] else f"optional (default: {param['default']})"
            print(f"      - {param['name']} ({param['type']}): {param['description']} [{required}]")

    # 5. Registry statistics
    print("\n[5] Registry statistics:")
    stats = registry.get_stats()
    print(f"[OK] Total tools: {stats['total_tools']}")
    print(f"   Categories: {stats['categories']}")
    print(f"   Permission level: {stats['permission_level']}")
    print("   Tools by category:")
    for cat, count in sorted(stats['tools_by_category'].items()):
        print(f"      - {cat}: {count}")


def demo_security_integration(registry: ToolRegistry):
    """Demonstrate security integration."""
    print_section("SECURITY INTEGRATION DEMO")

    # 1. Successful execution (READ permission)
    print("\n[1] Execute with sufficient permissions (READ):")
    result = registry.execute_tool("get_file_info", path="README.md")
    print_result(result, show_data=False)

    # 2. Create restricted registry
    print("\n[2] Create SAFE registry (no SYSTEM permission):")
    restricted_security = SecurityManager(
        permission_level=PermissionLevel.SAFE,
        use_persistent_audit=False
    )
    restricted_registry = ToolRegistry(security_manager=restricted_security)

    # Register a SYSTEM-level tool
    from jarvis.security import Permission
    from jarvis.tools import Tool

    def dangerous_op():
        return ToolResult(success=True, data="System operation")

    system_tool = Tool(
        name="system_operation",
        description="Dangerous system operation",
        function=dangerous_op,
        parameters=[],
        required_permission=Permission.SYSTEM,
        category="system",
        dangerous=True
    )
    restricted_registry.register_tool(system_tool)

    # Try to execute (should fail)
    print("\n[3] Try to execute SYSTEM tool with SAFE permissions:")
    result = restricted_registry.execute_tool("system_operation")
    print_result(result, show_data=False)

    # 4. Audit logging
    print("\n[4] Audit logging enabled:")
    print(f"   Security manager has audit logger: {registry.security.audit_logger is not None}")


def main():
    """Run complete demo."""
    print("\n" + "="*80)
    print("  JARVIS TOOL SYSTEM - COMPLETE INTEGRATION DEMO")
    print("="*80)
    print("\nThis demo shows:")
    print("  - Tool Registry with security integration")
    print("  - 9 built-in tools (file, system, search)")
    print("  - Parameter validation and error handling")
    print("  - Tool discovery and introspection")
    print("  - Permission-based access control")

    # Initialize registry with NORMAL permission level
    print("\n[SETUP] Initializing ToolRegistry with NORMAL permissions...")
    security_mgr = SecurityManager(
        permission_level=PermissionLevel.NORMAL,
        use_persistent_audit=False
    )
    registry = ToolRegistry(security_manager=security_mgr)

    # Register all built-in tools
    print("[SETUP] Registering built-in tools...")
    tools_to_register = [
        ReadFileTool(),
        ListDirectoryTool(),
        GetFileInfoTool(),
        SystemInfoTool(),
        ProcessListTool(),
        GetProcessInfoTool(),
        SearchFilesTool(security_manager=security_mgr),
        SearchContentTool(security_manager=security_mgr),
        HybridSearchTool(security_manager=security_mgr)
    ]

    for tool in tools_to_register:
        registry.register_tool(tool.to_tool())

    print(f"[SETUP] Registered {len(tools_to_register)} tools")

    # Run demos
    try:
        demo_registry_features(registry)
        demo_file_tools(registry)
        demo_system_tools(registry)
        demo_search_tools(registry)
        demo_security_integration(registry)

        print_section("DEMO COMPLETE")
        print("[OK] All demos executed successfully!")
        print("\nTool system features demonstrated:")
        print("  [OK] Tool registration and discovery")
        print("  [OK] Parameter validation")
        print("  [OK] Error handling")
        print("  [OK] Security integration")
        print("  [OK] File operations")
        print("  [OK] System monitoring")
        print("  [OK] Global search")
        print("  [OK] Audit logging")

    except Exception as e:
        print(f"\n[FAIL] ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
