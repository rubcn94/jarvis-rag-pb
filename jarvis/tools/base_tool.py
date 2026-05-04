"""Base Tool - Abstract base class for all tools."""
import logging
from abc import ABC, abstractmethod
from typing import Any

from jarvis.security import Permission
from jarvis.tools.tool_registry import Tool, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class BaseTool(ABC):
    """Abstract base class for all tools.

    Subclasses must implement:
    - name() - Tool name
    - description() - Tool description
    - parameters() - Parameter definitions
    - execute() - Execution logic
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description."""
        pass

    @property
    def category(self) -> str:
        """Tool category (override if needed)."""
        return "general"

    @property
    def required_permission(self) -> Permission:
        """Required permission (override if needed)."""
        return Permission.READ

    @property
    def dangerous(self) -> bool:
        """Is this tool dangerous? (override if needed)."""
        return False

    @property
    def requires_confirmation(self) -> bool:
        """Requires user confirmation? (override if needed)."""
        return self.dangerous

    @abstractmethod
    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        pass

    @abstractmethod
    def execute(self, **kwargs) -> ToolResult:
        """Execute tool logic.

        Args:
            **kwargs: Tool parameters

        Returns:
            ToolResult with execution outcome
        """
        pass

    def to_tool(self) -> Tool:
        """Convert BaseTool to Tool definition.

        Returns:
            Tool object ready for registration
        """
        return Tool(
            name=self.name,
            description=self.description,
            function=self.execute,
            parameters=self.parameters(),
            required_permission=self.required_permission,
            category=self.category,
            dangerous=self.dangerous,
            requires_confirmation=self.requires_confirmation
        )

    def validate_path(self, path: str) -> tuple[bool, str | None]:
        """Validate path parameter.

        Args:
            path: Path to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        from pathlib import Path

        try:
            p = Path(path)
            if not p.exists():
                return False, f"Path does not exist: {path}"
            return True, None
        except Exception as e:
            return False, f"Invalid path: {e}"

    def format_error(self, error: str) -> ToolResult:
        """Format error result.

        Args:
            error: Error message

        Returns:
            ToolResult with error
        """
        return ToolResult(success=False, error=error)

    def format_success(
        self,
        data: Any = None,
        metadata: dict[str, Any] = None
    ) -> ToolResult:
        """Format success result.

        Args:
            data: Result data
            metadata: Optional metadata

        Returns:
            ToolResult with success
        """
        return ToolResult(
            success=True,
            data=data,
            metadata=metadata or {}
        )
