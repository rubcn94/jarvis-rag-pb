"""Test open_directory with dynamic search.

Tests that open_directory can find and open directories dynamically.
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_open_directory_with_name():
    """Test opening directory by name (not path)."""
    print("=" * 70)
    print("TEST: Open Directory with Dynamic Search")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    # Test 1: Open by name (should use dynamic search)
    print("\n[Test 1] Open directory by name: 'RAG'")
    print("-" * 70)

    result = jarvis.tool_registry.execute_tool(
        "open_directory",
        path="RAG"
    )

    print(f"Success: {result.success}")
    if result.success:
        print(f"✅ Opened: {result.data.get('path')}")
    else:
        print(f"❌ Error: {result.error}")

    # Test 2: Open by absolute path (should work as before)
    # Use user profile dynamically
    import os
    user_profile = os.environ.get('USERPROFILE', '')
    test_path = os.path.join(user_profile, 'Documents') if user_profile else None

    if test_path:
        print(f"\n[Test 2] Open directory by path: '{test_path}'")
        print("-" * 70)

        result2 = jarvis.tool_registry.execute_tool(
            "open_directory",
            path=test_path
        )
    else:
        print("\n[Test 2] Skipped - No user profile found")
        result2 = None

    if result2:
        print(f"Success: {result2.success}")
        if result2.success:
            print(f"✅ Opened: {result2.data.get('path')}")
        else:
            print(f"❌ Error: {result2.error}")

    # Test 3: Nonexistent directory
    print("\n[Test 3] Open nonexistent directory: 'xyz123abc'")
    print("-" * 70)

    result3 = jarvis.tool_registry.execute_tool(
        "open_directory",
        path="xyz123abc"
    )

    print(f"Success: {result3.success}")
    if not result3.success:
        print(f"✅ Correctly failed: {result3.error}")
    else:
        print("❌ Should have failed but succeeded")

    print()


def test_open_directory_via_voice():
    """Test opening directory via natural language."""
    print("=" * 70)
    print("TEST: Open Directory via Voice Command")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    # Note: This would normally trigger open_directory
    # For now we test the tool directly
    queries = [
        "abreme la carpeta RAG",
        "abre el directorio proyectos",
        "muestra la carpeta GymTracker"
    ]

    for query in queries:
        print(f"\n🧑 Usuario: {query}")

        # Detect intent
        intent = jarvis._detect_intent(query)
        print(f"   Intent: {intent['type']}")

        is_open_directory = (
            intent['type'] == 'tool_execution' and
            intent['params'].get('tool') == 'open_directory'
        )

        if is_open_directory:
            print("   ✅ Correctly detected as open_directory")
        else:
            print("   ❌ Not detected as open_directory")

    print()


if __name__ == "__main__":
    print("\n[TEST] Open Directory - Dynamic Search\n")

    try:
        # Test 1: Direct tool execution
        test_open_directory_with_name()

        # Test 2: Voice command detection
        test_open_directory_via_voice()

        print("=" * 70)
        print("[OK] TESTS COMPLETED")
        print("=" * 70)
        print("\nNOTA: Los directorios se abrieron en Explorer.")
        print("Verifica que se hayan abierto las ventanas correctas.")

    except Exception as e:
        print(f"\n[ERROR] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
