"""Simple clipboard tests without pytest.

Run with: python tests/test_clipboard_simple.py
"""

import sys
import tempfile
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.clipboard import ClipboardManager
from jarvis.tools.builtin import ClipboardTool


def test_clipboard_manager():
    """Test ClipboardManager basic functionality."""
    print("\n=== Testing ClipboardManager ===")

    # Create temp storage
    temp_dir = tempfile.mkdtemp()
    storage_path = Path(temp_dir) / 'test_clipboard_history.json'
    manager = ClipboardManager(storage_path=storage_path)

    # Test 1: Availability
    print(f"[OK] Clipboard available: {manager.is_available()}")

    if not manager.is_available():
        print("[WARN] Clipboard not available (pyperclip not installed)")
        print("       Install with: pip install pyperclip")
        return

    # Test 2: Add to history
    manager._add_to_history("Test text 1", source="test")
    manager._add_to_history("Test text 2", source="test")

    history = manager.get_history()
    assert len(history) == 2, f"Expected 2 items, got {len(history)}"
    assert history[0]['text'] == "Test text 2", "Most recent should be first"
    print("[OK] History add works correctly")

    # Test 3: No consecutive duplicates
    manager._add_to_history("Same text", source="test")
    manager._add_to_history("Same text", source="test")

    history = manager.get_history()
    # Should have 3 items (the 2 from before + 1 new, not 2 duplicates)
    assert len(history) == 3, f"Expected 3 items (no duplicates), got {len(history)}"
    print("[OK] Duplicate prevention works")

    # Test 4: Search
    manager.clear_history()
    manager._add_to_history("Hello world", source="test")
    manager._add_to_history("Python programming", source="test")
    manager._add_to_history("Hello universe", source="test")

    results = manager.search_history("hello")
    assert len(results) == 2, f"Expected 2 results, got {len(results)}"
    print("[OK] Search works correctly")

    # Test 5: Get item
    item = manager.get_item(0)
    assert item is not None, "Should get most recent item"
    assert item['text'] == "Hello universe", "Most recent item should be 'Hello universe'"
    print("[OK] Get item works correctly")

    # Test 6: Stats
    stats = manager.get_stats()
    assert stats['available'] == True
    assert stats['history_count'] == 3
    print(f"[OK] Stats: {stats['history_count']} items, {stats['total_characters']} chars")

    # Test 7: Clear history
    manager.clear_history()
    assert len(manager.get_history()) == 0, "History should be empty"
    print("[OK] Clear history works")

    print("\n[PASS] All ClipboardManager tests passed!")


def test_clipboard_tool():
    """Test ClipboardTool integration."""
    print("\n=== Testing ClipboardTool ===")

    # Create temp storage
    temp_dir = tempfile.mkdtemp()
    storage_path = Path(temp_dir) / 'test_clipboard_history.json'
    manager = ClipboardManager(storage_path=storage_path)
    tool = ClipboardTool(clipboard_manager=manager)

    if not manager.is_available():
        print("[WARN] Clipboard not available - skipping tool tests")
        return

    # Test 1: Copy
    result = tool.execute(action="copy", text="Test clipboard text")
    assert result.success == True, "Copy should succeed"
    assert result.data['length'] == len("Test clipboard text")
    print("[OK] Copy action works")

    # Test 2: Paste
    result = tool.execute(action="paste")
    assert result.success == True, "Paste should succeed"
    assert result.data['text'] == "Test clipboard text"
    print("[OK] Paste action works")

    # Test 3: History
    tool.execute(action="copy", text="Item 1")
    tool.execute(action="copy", text="Item 2")

    result = tool.execute(action="history")
    assert result.success == True
    assert len(result.data['items']) >= 2
    print(f"[OK] History action works ({len(result.data['items'])} items)")

    # Test 4: Search
    result = tool.execute(action="search", query="Item")
    assert result.success == True
    assert len(result.data['items']) >= 2
    print(f"[OK] Search action works ({len(result.data['items'])} results)")

    # Test 5: Stats
    result = tool.execute(action="stats")
    assert result.success == True
    assert 'stats' in result.data
    print("[OK] Stats action works")

    # Test 6: Clear
    result = tool.execute(action="clear")
    assert result.success == True
    print("[OK] Clear action works")

    # Test 7: Invalid action
    result = tool.execute(action="invalid")
    assert result.success == False
    assert "unknown" in result.error.lower()
    print("[OK] Invalid action handled correctly")

    # Test 8: Capabilities
    caps = tool.get_capabilities()
    assert 'available' in caps
    assert 'actions' in caps
    print(f"[OK] Capabilities: {len(caps['actions'])} actions available")

    print("\n[PASS] All ClipboardTool tests passed!")


def main():
    """Run all tests."""
    print("=" * 60)
    print("CLIPBOARD TOOL TEST SUITE")
    print("=" * 60)

    try:
        test_clipboard_manager()
        test_clipboard_tool()

        print("\n" + "=" * 60)
        print("[SUCCESS] ALL TESTS PASSED!")
        print("=" * 60)

    except AssertionError as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        return 1

    except Exception as e:
        print(f"\n[ERROR] UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)
