"""Clipboard Manager - Cross-platform clipboard operations with history.

Features:
- Copy/paste text (cross-platform)
- Clipboard history (last 10 items)
- Search history
- Watch clipboard for changes
- Persistence to disk
"""

import json
import logging
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ClipboardManager:
    """Manage clipboard operations with history and watch capabilities."""

    MAX_HISTORY = 10  # Keep last 10 clipboard items
    WATCH_INTERVAL = 0.5  # Check clipboard every 500ms when watching

    def __init__(self, storage_path: Path | None = None, enable_history: bool = True):
        """Initialize clipboard manager.

        Args:
            storage_path: Path to save clipboard history (default: ~/.jarvis/clipboard_history.json)
            enable_history: Enable clipboard history tracking
        """
        self.enable_history = enable_history

        # Storage setup
        if storage_path is None:
            storage_path = Path.home() / '.jarvis' / 'clipboard_history.json'

        self.storage_path = storage_path
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)

        # History
        self.history: list[dict[str, Any]] = []

        # Watch mode
        self._watching = False
        self._watch_thread: threading.Thread | None = None
        self._last_content: str | None = None

        # Try to import pyperclip
        try:
            import pyperclip
            self.pyperclip = pyperclip
            self._available = True
            logger.info("✓ Clipboard manager initialized")
        except ImportError:
            logger.warning("✗ pyperclip not available - clipboard functionality disabled")
            logger.warning("Install with: pip install pyperclip")
            self.pyperclip = None
            self._available = False

        # Load history
        if self.enable_history:
            self._load_history()

    def is_available(self) -> bool:
        """Check if clipboard functionality is available."""
        return self._available

    def copy(self, text: str, save_to_history: bool = True) -> bool:
        """Copy text to clipboard.

        Args:
            text: Text to copy
            save_to_history: Save to clipboard history

        Returns:
            True if successful, False otherwise
        """
        if not self._available:
            logger.error("Clipboard not available")
            return False

        try:
            self.pyperclip.copy(text)

            # Add to history
            if save_to_history and self.enable_history:
                self._add_to_history(text, source="manual")

            logger.info(f"✓ Copied to clipboard ({len(text)} chars)")
            return True

        except Exception as e:
            logger.error(f"Failed to copy to clipboard: {e}")
            return False

    def paste(self) -> str | None:
        """Paste text from clipboard.

        Returns:
            Clipboard text or None if unavailable
        """
        if not self._available:
            logger.error("Clipboard not available")
            return None

        try:
            text = self.pyperclip.paste()
            logger.info(f"✓ Pasted from clipboard ({len(text)} chars)")
            return text

        except Exception as e:
            logger.error(f"Failed to paste from clipboard: {e}")
            return None

    def clear(self) -> bool:
        """Clear clipboard content.

        Returns:
            True if successful, False otherwise
        """
        return self.copy("", save_to_history=False)

    def get_history(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Get clipboard history.

        Args:
            limit: Maximum number of items to return (default: all)

        Returns:
            List of history items with metadata
        """
        if limit is None:
            return self.history.copy()

        return self.history[:limit]

    def search_history(self, query: str, case_sensitive: bool = False) -> list[dict[str, Any]]:
        """Search clipboard history.

        Args:
            query: Search query
            case_sensitive: Case-sensitive search

        Returns:
            Matching history items
        """
        if not case_sensitive:
            query = query.lower()

        results = []
        for item in self.history:
            text = item['text']
            if not case_sensitive:
                text = text.lower()

            if query in text:
                results.append(item)

        return results

    def get_item(self, index: int) -> dict[str, Any] | None:
        """Get specific history item by index.

        Args:
            index: History index (0 = most recent)

        Returns:
            History item or None if not found
        """
        if 0 <= index < len(self.history):
            return self.history[index]
        return None

    def copy_from_history(self, index: int) -> bool:
        """Copy item from history back to clipboard.

        Args:
            index: History index (0 = most recent)

        Returns:
            True if successful, False otherwise
        """
        item = self.get_item(index)
        if item:
            return self.copy(item['text'], save_to_history=False)
        return False

    def clear_history(self) -> bool:
        """Clear clipboard history.

        Returns:
            True if successful, False otherwise
        """
        self.history.clear()
        self._save_history()
        logger.info("✓ Clipboard history cleared")
        return True

    def start_watch(self, callback: Callable | None = None) -> bool:
        """Start watching clipboard for changes.

        Args:
            callback: Optional callback function(text) called on changes

        Returns:
            True if started, False if already watching
        """
        if not self._available:
            logger.error("Clipboard not available")
            return False

        if self._watching:
            logger.warning("Already watching clipboard")
            return False

        self._watching = True
        self._last_content = self.paste()

        def watch_loop():
            while self._watching:
                try:
                    current = self.paste()

                    # Detect change
                    if current != self._last_content:
                        logger.info(f"📋 Clipboard changed ({len(current)} chars)")

                        # Add to history
                        if self.enable_history:
                            self._add_to_history(current, source="watch")

                        # Call callback
                        if callback:
                            try:
                                callback(current)
                            except Exception as e:
                                logger.error(f"Callback error: {e}")

                        self._last_content = current

                    time.sleep(self.WATCH_INTERVAL)

                except Exception as e:
                    logger.error(f"Watch loop error: {e}")
                    time.sleep(self.WATCH_INTERVAL)

        self._watch_thread = threading.Thread(target=watch_loop, daemon=True)
        self._watch_thread.start()

        logger.info("✓ Started watching clipboard")
        return True

    def stop_watch(self) -> bool:
        """Stop watching clipboard.

        Returns:
            True if stopped, False if not watching
        """
        if not self._watching:
            logger.warning("Not watching clipboard")
            return False

        self._watching = False

        if self._watch_thread:
            self._watch_thread.join(timeout=2.0)
            self._watch_thread = None

        logger.info("✓ Stopped watching clipboard")
        return True

    def is_watching(self) -> bool:
        """Check if currently watching clipboard."""
        return self._watching

    def get_stats(self) -> dict[str, Any]:
        """Get clipboard statistics.

        Returns:
            Statistics dictionary
        """
        total_chars = sum(len(item['text']) for item in self.history)
        avg_chars = total_chars / len(self.history) if self.history else 0

        sources = {}
        for item in self.history:
            source = item.get('source', 'unknown')
            sources[source] = sources.get(source, 0) + 1

        return {
            'available': self._available,
            'watching': self._watching,
            'history_enabled': self.enable_history,
            'history_count': len(self.history),
            'total_characters': total_chars,
            'avg_characters': round(avg_chars, 1),
            'sources': sources
        }

    def _add_to_history(self, text: str, source: str = "manual"):
        """Add item to clipboard history.

        Args:
            text: Text to add
            source: How it was added (manual, watch, etc.)
        """
        # Don't add duplicates of most recent item
        if self.history and self.history[0]['text'] == text:
            return

        # Don't add empty strings
        if not text.strip():
            return

        item = {
            'text': text,
            'timestamp': datetime.now().isoformat(),
            'source': source,
            'length': len(text)
        }

        # Add to front of list (most recent first)
        self.history.insert(0, item)

        # Keep only MAX_HISTORY items
        if len(self.history) > self.MAX_HISTORY:
            self.history = self.history[:self.MAX_HISTORY]

        # Save to disk
        self._save_history()

    def _save_history(self):
        """Save clipboard history to disk."""
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save clipboard history: {e}")

    def _load_history(self):
        """Load clipboard history from disk."""
        if not self.storage_path.exists():
            return

        try:
            with open(self.storage_path, encoding='utf-8') as f:
                self.history = json.load(f)

            logger.info(f"✓ Loaded {len(self.history)} clipboard history items")

        except Exception as e:
            logger.error(f"Failed to load clipboard history: {e}")
            self.history = []
