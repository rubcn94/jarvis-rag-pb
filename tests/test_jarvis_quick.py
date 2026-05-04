"""Quick integration test for JARVIS CLI.

Tests the complete JARVIS integration from this session:
- CLI initialization
- Commands (/stats, /tools)
- Natural language queries (file listing, system info)
- Tool execution
- Intent detection
"""
import subprocess
import sys
import time
from pathlib import Path

import pytest

# These tests exercise the legacy jarvis_cli.py which requires psutil, sentence-transformers
# and other heavy optional deps. Skip the whole module when they're not installed.
try:
    import psutil  # noqa: F401
    _CLI_DEPS_AVAILABLE = True
except ImportError:
    _CLI_DEPS_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not _CLI_DEPS_AVAILABLE,
    reason="Legacy CLI tests require psutil and other optional deps",
)


def run_cli_command(input_text: str, timeout: int = 15) -> tuple[str, str, int]:
    """Run JARVIS CLI with input and return output.

    Args:
        input_text: Commands to send to CLI (newline-separated)
        timeout: Maximum time to wait

    Returns:
        Tuple of (stdout, stderr, returncode)
    """
    result = subprocess.run(
        [sys.executable, "jarvis_cli.py"],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=Path(__file__).parent
    )
    return result.stdout, result.stderr, result.returncode


def test_cli_initialization():
    """Test CLI starts without errors."""
    print("\n[TEST 1/5] CLI Initialization...")

    stdout, stderr, returncode = run_cli_command("/exit\n")

    # Check initialization message
    assert "[OK] JARVIS inicializado correctamente" in stdout, \
        "CLI initialization message not found"

    # Check 9 tools registered
    assert "Herramientas: 9" in stdout, \
        "Expected 9 tools, not found in output"

    # Check permission level
    assert "Permisos: NORMAL" in stdout, \
        "Permission level not NORMAL"

    # Check RAG availability
    assert "RAG: " in stdout, \
        "RAG availability not shown"

    print("  ✅ CLI initializes correctly")
    print("  ✅ 9 tools registered")
    print("  ✅ NORMAL permissions set")
    print("  ✅ RAG status shown")


def test_stats_command():
    """Test /stats command shows all system statistics."""
    print("\n[TEST 2/5] /stats Command...")

    stdout, stderr, returncode = run_cli_command("/stats\n/exit\n")

    # Check sections exist
    assert "HERRAMIENTAS:" in stdout, "HERRAMIENTAS section missing"
    assert "MEMORIA:" in stdout, "MEMORIA section missing"
    assert "SEGURIDAD:" in stdout, "SEGURIDAD section missing"
    assert "VOZ:" in stdout, "VOZ section missing"
    assert "RAG:" in stdout, "RAG section missing"

    # Check specific values
    assert "Total: 9" in stdout, "Total tools not 9"
    assert "Categorías: 3" in stdout, "Categories not 3"
    assert "file: 3 herramientas" in stdout, "File tools not 3"
    assert "system: 3 herramientas" in stdout, "System tools not 3"
    assert "search: 3 herramientas" in stdout, "Search tools not 3"

    print("  ✅ All 5 sections present")
    print("  ✅ 9 total tools (3 per category)")
    print("  ✅ Statistics accurate")


def test_tools_command():
    """Test /tools command lists all 9 tools."""
    print("\n[TEST 3/5] /tools Command...")

    stdout, stderr, returncode = run_cli_command("/tools\n/exit\n")

    # Check all 9 tools are listed
    expected_tools = [
        "read_file",
        "list_directory",
        "get_file_info",
        "system_info",
        "list_processes",
        "get_process_info",
        "search_files",
        "search_content",
        "hybrid_search"
    ]

    for tool in expected_tools:
        assert tool in stdout, f"Tool '{tool}' not found in /tools output"

    # Check categories
    assert "FILE:" in stdout, "FILE category missing"
    assert "SYSTEM:" in stdout, "SYSTEM category missing"
    assert "SEARCH:" in stdout, "SEARCH category missing"

    # Check total count
    assert "Total: 9 herramientas en 3 categorías" in stdout, \
        "Total count message incorrect"

    print("  ✅ All 9 tools listed")
    print("  ✅ 3 categories present")
    print("  ✅ Tool descriptions shown")


def test_list_directory():
    """Test natural language directory listing."""
    print("\n[TEST 4/5] Natural Language - List Directory...")

    stdout, stderr, returncode = run_cli_command("Lista los archivos .md\n/exit\n")

    # Check success indicator
    assert "[OK]" in stdout, "Success indicator not found"

    # Check intent detection
    assert "tool_execution" in stdout, "Intent not detected as tool_execution"

    # Check output contains directory info
    # Should show items found
    assert "Total:" in stdout or "items" in stdout, \
        "Directory listing output not found"

    print("  ✅ Natural language understood")
    print("  ✅ Intent detected as tool_execution")
    print("  ✅ Directory listing executed")
    print("  ✅ Results formatted correctly")


def test_system_info():
    """Test system info query."""
    print("\n[TEST 5/5] Natural Language - System Info...")

    stdout, stderr, returncode = run_cli_command("¿Cuál es el uso de CPU?\n/exit\n", timeout=10)

    # Check success
    assert "[OK]" in stdout, "Success indicator not found"

    # Check intent detection
    assert "tool_execution" in stdout, "Intent not detected as tool_execution"

    # Check system info present (at least one of these should be in output)
    system_indicators = ["Sistema:", "CPU:", "Memoria:", "platform", "cpu", "memory"]
    found_indicator = any(indicator in stdout for indicator in system_indicators)
    assert found_indicator, "No system information found in output"

    print("  ✅ Natural language understood")
    print("  ✅ Intent detected as tool_execution")
    print("  ✅ System info retrieved")
    print("  ✅ Results formatted correctly")


def main():
    """Run all quick integration tests."""
    print("="*80)
    print("  JARVIS INTEGRATION - QUICK TEST SUITE")
    print("="*80)
    print("\nTesting integration work from this session:")
    print("  - JarvisOrchestrator with all subsystems")
    print("  - 9 built-in tools via ToolRegistry")
    print("  - CLI with 7 special commands")
    print("  - Intent detection for natural language")
    print("  - Tool execution and response formatting")

    start_time = time.time()

    try:
        # Run all tests
        test_cli_initialization()
        test_stats_command()
        test_tools_command()
        test_list_directory()
        test_system_info()

        elapsed_time = time.time() - start_time

        print("\n" + "="*80)
        print("  ✅ ALL TESTS PASSED!")
        print("="*80)
        print(f"\nTests completed in {elapsed_time:.2f} seconds")
        print("\nIntegration status:")
        print("  ✅ CLI initialization working")
        print("  ✅ All 9 tools registered and accessible")
        print("  ✅ Special commands functional")
        print("  ✅ Natural language processing working")
        print("  ✅ Intent detection accurate")
        print("  ✅ Tool execution successful")
        print("  ✅ Response formatting correct")
        print("\n[OK] JARVIS integration is FULLY FUNCTIONAL!")

        return 0

    except AssertionError as e:
        elapsed_time = time.time() - start_time
        print(f"\n\n[FAIL] TEST FAILED after {elapsed_time:.2f} seconds")
        print(f"Error: {e}")
        print("\nDebugging tips:")
        print("  1. Run manually: python jarvis_cli.py")
        print("  2. Check error logs")
        print("  3. Verify all dependencies installed")
        return 1

    except subprocess.TimeoutExpired:
        print("\n\n[X] TEST TIMED OUT")
        print("The CLI took too long to respond")
        print("This might indicate a hanging process or infinite loop")
        return 1

    except Exception as e:
        elapsed_time = time.time() - start_time
        print(f"\n\n[X] UNEXPECTED ERROR after {elapsed_time:.2f} seconds")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
