"""Tests for Clipboard Tool and ClipboardManager.

Tests:
- Basic copy/paste operations
- Clipboard history tracking
- Search in history
- Watch mode (basic - no actual watching in tests)
- Statistics
"""

import sys
import tempfile
from pathlib import Path

import pytest

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.clipboard import ClipboardManager
from jarvis.tools.builtin import ClipboardTool


class TestClipboardManager:
    """Test ClipboardManager functionality."""

    def setup_method(self):
        """Setup test with temporary storage."""
        self.temp_dir = tempfile.mkdtemp()
        self.storage_path = Path(self.temp_dir) / 'test_clipboard_history.json'
        self.manager = ClipboardManager(storage_path=self.storage_path)

    def test_availability(self):
        """Test clipboard availability check."""
        # Note: This may be False if pyperclip is not installed
        # The test should not fail, just verify the check works
        available = self.manager.is_available()
        assert isinstance(available, bool)

    def test_history_add(self):
        """Test adding items to history."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        # Add item via _add_to_history
        self.manager._add_to_history("Test text 1", source="test")
        self.manager._add_to_history("Test text 2", source="test")

        history = self.manager.get_history()
        assert len(history) == 2
        assert history[0]['text'] == "Test text 2"  # Most recent first
        assert history[1]['text'] == "Test text 1"

    def test_history_limit(self):
        """Test history respects MAX_HISTORY limit."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        # Add more than MAX_HISTORY items
        for i in range(15):
            self.manager._add_to_history(f"Test {i}", source="test")

        history = self.manager.get_history()
        assert len(history) == ClipboardManager.MAX_HISTORY

    def test_history_no_duplicates(self):
        """Test history doesn't add consecutive duplicates."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.manager._add_to_history("Same text", source="test")
        self.manager._add_to_history("Same text", source="test")

        history = self.manager.get_history()
        assert len(history) == 1

    def test_search_history(self):
        """Test searching clipboard history."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.manager._add_to_history("Hello world", source="test")
        self.manager._add_to_history("Python programming", source="test")
        self.manager._add_to_history("Hello universe", source="test")

        results = self.manager.search_history("hello")
        assert len(results) == 2
        assert all("hello" in item['text'].lower() for item in results)

    def test_get_item(self):
        """Test getting specific history item."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.manager._add_to_history("Item 1", source="test")
        self.manager._add_to_history("Item 2", source="test")

        item = self.manager.get_item(0)
        assert item is not None
        assert item['text'] == "Item 2"  # Most recent

        item = self.manager.get_item(1)
        assert item is not None
        assert item['text'] == "Item 1"

        item = self.manager.get_item(99)
        assert item is None

    def test_clear_history(self):
        """Test clearing clipboard history."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.manager._add_to_history("Test 1", source="test")
        self.manager._add_to_history("Test 2", source="test")

        assert len(self.manager.get_history()) == 2

        self.manager.clear_history()
        assert len(self.manager.get_history()) == 0

    def test_stats(self):
        """Test getting clipboard statistics."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.manager._add_to_history("Test", source="manual")
        self.manager._add_to_history("Another test", source="watch")

        stats = self.manager.get_stats()

        assert stats['available'] == True
        assert stats['watching'] == False
        assert stats['history_count'] == 2
        assert 'total_characters' in stats
        assert 'sources' in stats
        assert stats['sources']['manual'] == 1
        assert stats['sources']['watch'] == 1


class TestClipboardTool:
    """Test ClipboardTool integration."""

    def setup_method(self):
        """Setup test with temporary storage."""
        self.temp_dir = tempfile.mkdtemp()
        self.storage_path = Path(self.temp_dir) / 'test_clipboard_history.json'
        self.manager = ClipboardManager(storage_path=self.storage_path)
        self.tool = ClipboardTool(clipboard_manager=self.manager)

    def test_tool_availability(self):
        """Test tool availability check."""
        if not self.manager.is_available():
            result = self.tool.execute(action="paste")
            assert result.success == False
            assert "not available" in result.error.lower()
        else:
            # If available, basic operations should work
            result = self.tool.execute(action="stats")
            assert result.success == True

    def test_copy_action(self):
        """Test copy action."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        result = self.tool.execute(action="copy", text="Test clipboard text")

        assert result.success == True
        assert "copied" in result.data['message'].lower()
        assert result.data['length'] == len("Test clipboard text")

    def test_copy_missing_text(self):
        """Test copy action without text parameter."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        result = self.tool.execute(action="copy")

        assert result.success == False
        assert "missing" in result.error.lower()

    def test_paste_action(self):
        """Test paste action."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        # Copy something first
        self.tool.execute(action="copy", text="Paste test")

        # Now paste
        result = self.tool.execute(action="paste")

        assert result.success == True
        assert result.data['text'] == "Paste test"

    def test_history_action(self):
        """Test history action."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        # Add some items
        self.tool.execute(action="copy", text="History item 1")
        self.tool.execute(action="copy", text="History item 2")

        result = self.tool.execute(action="history")

        assert result.success == True
        assert len(result.data['items']) == 2
        assert result.data['items'][0]['preview'].startswith("History item 2")

    def test_history_with_limit(self):
        """Test history action with limit."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        # Add 5 items
        for i in range(5):
            self.tool.execute(action="copy", text=f"Item {i}")

        result = self.tool.execute(action="history", limit=3)

        assert result.success == True
        assert len(result.data['items']) == 3

    def test_search_action(self):
        """Test search action."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.tool.execute(action="copy", text="Python code example")
        self.tool.execute(action="copy", text="JavaScript code example")
        self.tool.execute(action="copy", text="Random text")

        result = self.tool.execute(action="search", query="code")

        assert result.success == True
        assert len(result.data['items']) == 2

    def test_search_no_results(self):
        """Test search with no results."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.tool.execute(action="copy", text="Some text")

        result = self.tool.execute(action="search", query="nonexistent")

        assert result.success == True
        assert len(result.data['items']) == 0

    def test_clear_action(self):
        """Test clear clipboard action."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.tool.execute(action="copy", text="To be cleared")

        result = self.tool.execute(action="clear")

        assert result.success == True

        # Clipboard should be empty now
        paste_result = self.tool.execute(action="paste")
        assert paste_result.data['text'] == ""

    def test_stats_action(self):
        """Test stats action."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        self.tool.execute(action="copy", text="Test")

        result = self.tool.execute(action="stats")

        assert result.success == True
        assert 'stats' in result.data
        assert result.data['stats']['history_count'] >= 1

    def test_invalid_action(self):
        """Test invalid action."""
        if not self.manager.is_available():
            pytest.skip("Clipboard not available")

        result = self.tool.execute(action="invalid_action")

        assert result.success == False
        assert "unknown action" in result.error.lower()

    def test_capabilities(self):
        """Test getting tool capabilities."""
        caps = self.tool.get_capabilities()

        assert 'available' in caps
        assert 'watching' in caps
        assert 'actions' in caps
        assert isinstance(caps['actions'], list)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
