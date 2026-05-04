"""Clipboard Tool - Manage clipboard operations in JARVIS.

Supported actions:
- copy: Copy text to clipboard
- paste: Get text from clipboard
- clear: Clear clipboard
- history: Show clipboard history
- search: Search clipboard history
- get: Get specific history item
- restore: Restore history item to clipboard
- watch: Start/stop clipboard monitoring
- stats: Get clipboard statistics
"""

import logging
from typing import Any

from jarvis.clipboard import ClipboardManager
from jarvis.security.security_manager import Permission
from jarvis.tools.base_tool import BaseTool
from jarvis.tools.tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class ClipboardTool(BaseTool):
    """Tool for clipboard operations with history and watch capabilities."""

    def __init__(self, clipboard_manager: ClipboardManager | None = None):
        """Initialize clipboard tool.

        Args:
            clipboard_manager: Optional ClipboardManager instance (will create one if None)
        """
        super().__init__()
        self.clipboard_manager = clipboard_manager or ClipboardManager()

    @property
    def name(self) -> str:
        return "clipboard"

    @property
    def description(self) -> str:
        return "Gestiona portapapeles: copiar, pegar, historial, búsqueda. Ejemplos: 'copia esto', 'pega', 'historial clipboard'"

    def parameters(self) -> list:
        return [
            ToolParameter(
                name="action",
                type=ParameterType.STRING,
                description="Acción: copy/paste/clear/history/search/get/restore/watch/stats",
                required=True
            ),
            ToolParameter(
                name="text",
                type=ParameterType.STRING,
                description="Texto a copiar (para 'copy')",
                required=False
            ),
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Query de búsqueda (para 'search')",
                required=False
            ),
            ToolParameter(
                name="index",
                type=ParameterType.INTEGER,
                description="Índice del historial (para 'get'/'restore', 0 = más reciente)",
                required=False
            ),
            ToolParameter(
                name="limit",
                type=ParameterType.INTEGER,
                description="Límite de items (para 'history')",
                required=False
            ),
            ToolParameter(
                name="enable",
                type=ParameterType.BOOLEAN,
                description="Activar/desactivar (para 'watch')",
                required=False
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.READ  # Clipboard is generally safe, READ access

    @property
    def category(self) -> str:
        return "system"

    def execute(
        self,
        action: str,
        text: str | None = None,
        query: str | None = None,
        index: int | None = None,
        limit: int | None = None,
        enable: bool | None = None
    ) -> ToolResult:
        """Execute clipboard action.

        Args:
            action: Action to perform
            text: Text to copy (for 'copy')
            query: Search query (for 'search')
            index: History index (for 'get'/'restore')
            limit: History limit (for 'history')
            enable: Enable/disable (for 'watch')

        Returns:
            ToolResult with success status and data
        """
        # Check availability
        if not self.clipboard_manager.is_available():
            return ToolResult(
                success=False,
                error="Clipboard not available. Install pyperclip: pip install pyperclip"
            )

        action_lower = action.lower()

        # COPY: Copy text to clipboard
        if action_lower in ['copy', 'copiar', 'c']:
            if not text:
                return ToolResult(success=False, error="Missing 'text' parameter for copy action")

            success = self.clipboard_manager.copy(text)
            if success:
                return ToolResult(
                    success=True,
                    data={
                        "message": f"✓ Copied to clipboard ({len(text)} characters)",
                        "length": len(text)
                    }
                )
            else:
                return ToolResult(success=False, error="Failed to copy to clipboard")

        # PASTE: Get text from clipboard
        elif action_lower in ['paste', 'pegar', 'p', 'get']:
            content = self.clipboard_manager.paste()
            if content is not None:
                return ToolResult(
                    success=True,
                    data={
                        "text": content,
                        "length": len(content),
                        "preview": content[:100] + "..." if len(content) > 100 else content
                    }
                )
            else:
                return ToolResult(success=False, error="Failed to paste from clipboard")

        # CLEAR: Clear clipboard
        elif action_lower in ['clear', 'limpiar', 'borrar']:
            success = self.clipboard_manager.clear()
            if success:
                return ToolResult(
                    success=True,
                    data={"message": "✓ Clipboard cleared"}
                )
            else:
                return ToolResult(success=False, error="Failed to clear clipboard")

        # HISTORY: Show clipboard history
        elif action_lower in ['history', 'historial', 'h', 'list']:
            history = self.clipboard_manager.get_history(limit=limit)

            if not history:
                return ToolResult(
                    success=True,
                    data={
                        "message": "Clipboard history is empty",
                        "items": []
                    }
                )

            # Format history items
            formatted = []
            for i, item in enumerate(history):
                preview = item['text'][:50] + "..." if len(item['text']) > 50 else item['text']
                formatted.append({
                    "index": i,
                    "preview": preview,
                    "length": item['length'],
                    "timestamp": item['timestamp'],
                    "source": item.get('source', 'unknown')
                })

            return ToolResult(
                success=True,
                data={
                    "message": f"Showing {len(formatted)} clipboard history items",
                    "items": formatted,
                    "total": len(history)
                }
            )

        # SEARCH: Search clipboard history
        elif action_lower in ['search', 'buscar', 's', 'find']:
            if not query:
                return ToolResult(success=False, error="Missing 'query' parameter for search action")

            results = self.clipboard_manager.search_history(query)

            if not results:
                return ToolResult(
                    success=True,
                    data={
                        "message": f"No results found for '{query}'",
                        "items": []
                    }
                )

            # Format results
            formatted = []
            for i, item in enumerate(results):
                preview = item['text'][:50] + "..." if len(item['text']) > 50 else item['text']
                formatted.append({
                    "index": i,
                    "preview": preview,
                    "length": item['length'],
                    "timestamp": item['timestamp']
                })

            return ToolResult(
                success=True,
                data={
                    "message": f"Found {len(results)} results for '{query}'",
                    "items": formatted,
                    "query": query
                }
            )

        # GET: Get specific history item
        elif action_lower in ['get_item', 'item']:
            if index is None:
                return ToolResult(success=False, error="Missing 'index' parameter for get action")

            item = self.clipboard_manager.get_item(index)

            if not item:
                return ToolResult(
                    success=False,
                    error=f"No history item at index {index}"
                )

            return ToolResult(
                success=True,
                data={
                    "text": item['text'],
                    "length": item['length'],
                    "timestamp": item['timestamp'],
                    "source": item.get('source', 'unknown')
                }
            )

        # RESTORE: Restore history item to clipboard
        elif action_lower in ['restore', 'recuperar', 'r']:
            if index is None:
                return ToolResult(success=False, error="Missing 'index' parameter for restore action")

            success = self.clipboard_manager.copy_from_history(index)

            if success:
                item = self.clipboard_manager.get_item(index)
                return ToolResult(
                    success=True,
                    data={
                        "message": f"✓ Restored history item #{index} to clipboard",
                        "length": item['length'] if item else 0
                    }
                )
            else:
                return ToolResult(
                    success=False,
                    error=f"Failed to restore history item #{index}"
                )

        # WATCH: Start/stop clipboard monitoring
        elif action_lower in ['watch', 'monitor', 'observar', 'w']:
            if enable is None:
                # Toggle watch status
                if self.clipboard_manager.is_watching():
                    enable = False
                else:
                    enable = True

            if enable:
                success = self.clipboard_manager.start_watch()
                if success:
                    return ToolResult(
                        success=True,
                        data={"message": "✓ Started watching clipboard"}
                    )
                else:
                    return ToolResult(success=False, error="Failed to start watching clipboard")
            else:
                success = self.clipboard_manager.stop_watch()
                if success:
                    return ToolResult(
                        success=True,
                        data={"message": "✓ Stopped watching clipboard"}
                    )
                else:
                    return ToolResult(success=False, error="Failed to stop watching clipboard")

        # CLEAR_HISTORY: Clear clipboard history
        elif action_lower in ['clear_history', 'limpiar_historial', 'reset']:
            success = self.clipboard_manager.clear_history()
            if success:
                return ToolResult(
                    success=True,
                    data={"message": "✓ Clipboard history cleared"}
                )
            else:
                return ToolResult(success=False, error="Failed to clear clipboard history")

        # STATS: Get clipboard statistics
        elif action_lower in ['stats', 'estadisticas', 'info']:
            stats = self.clipboard_manager.get_stats()

            return ToolResult(
                success=True,
                data={
                    "message": "Clipboard statistics",
                    "stats": stats
                }
            )

        # Unknown action
        else:
            return ToolResult(
                success=False,
                error=f"Unknown action '{action}'. Valid actions: copy, paste, clear, history, search, get, restore, watch, stats"
            )

    def get_capabilities(self) -> dict[str, Any]:
        """Get clipboard tool capabilities."""
        return {
            "available": self.clipboard_manager.is_available(),
            "watching": self.clipboard_manager.is_watching(),
            "history_enabled": self.clipboard_manager.enable_history,
            "history_count": len(self.clipboard_manager.history),
            "actions": [
                "copy", "paste", "clear",
                "history", "search", "get", "restore",
                "watch", "clear_history", "stats"
            ]
        }
