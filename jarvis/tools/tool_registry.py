"""Tool Registry - Centralized tool management with security."""
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from jarvis.security import Permission, PermissionLevel, SecurityManager

logger = logging.getLogger(__name__)


class ParameterType(Enum):
    """Parameter type enumeration."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    PATH = "path"
    LIST = "list"
    DICT = "dict"


@dataclass
class ToolParameter:
    """Tool parameter definition."""
    name: str
    type: ParameterType
    description: str
    required: bool = True
    default: Any = None
    validation: Callable[[Any], bool] | None = None

    def validate(self, value: Any) -> tuple[bool, str | None]:
        """Validate parameter value.

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check required
        if self.required and value is None:
            return False, f"Parameter '{self.name}' is required"

        # Use default if not provided
        if value is None:
            value = self.default

        # Type validation
        if value is not None:
            if self.type == ParameterType.STRING and not isinstance(value, str):
                return False, f"Parameter '{self.name}' must be a string"
            elif self.type == ParameterType.INTEGER and not isinstance(value, int):
                return False, f"Parameter '{self.name}' must be an integer"
            elif self.type == ParameterType.FLOAT and not isinstance(value, (int, float)):
                return False, f"Parameter '{self.name}' must be a number"
            elif self.type == ParameterType.BOOLEAN and not isinstance(value, bool):
                return False, f"Parameter '{self.name}' must be a boolean"
            elif self.type == ParameterType.PATH and not isinstance(value, str):
                return False, f"Parameter '{self.name}' must be a path string"
            elif self.type == ParameterType.LIST and not isinstance(value, list):
                return False, f"Parameter '{self.name}' must be a list"
            elif self.type == ParameterType.DICT and not isinstance(value, dict):
                return False, f"Parameter '{self.name}' must be a dictionary"

        # Custom validation
        if value is not None and self.validation:
            try:
                if not self.validation(value):
                    return False, f"Parameter '{self.name}' failed validation"
            except Exception as e:
                return False, f"Validation error for '{self.name}': {e}"

        return True, None


@dataclass
class ToolResult:
    """Tool execution result."""
    success: bool
    data: Any = None
    error: str | None = None
    execution_time: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.success,
            'data': self.data,
            'error': self.error,
            'execution_time': self.execution_time,
            'metadata': self.metadata
        }


@dataclass
class Tool:
    """Tool definition."""
    name: str
    description: str
    function: Callable
    parameters: list[ToolParameter]
    required_permission: Permission
    category: str = "general"
    dangerous: bool = False
    requires_confirmation: bool = False
    timeout: float | None = 30.0  # Default 30 second timeout (None = no timeout)

    def validate_parameters(self, params: dict[str, Any]) -> tuple[bool, str | None]:
        """Validate all parameters.

        Returns:
            Tuple of (is_valid, error_message)
        """
        for param_def in self.parameters:
            value = params.get(param_def.name)
            is_valid, error = param_def.validate(value)
            if not is_valid:
                return False, error

        return True, None

    def execute(self, **kwargs) -> ToolResult:
        """Execute tool with parameters.

        Returns:
            ToolResult with execution outcome
        """
        import time

        start_time = time.time()

        try:
            # Validate parameters
            is_valid, error = self.validate_parameters(kwargs)
            if not is_valid:
                return ToolResult(
                    success=False,
                    error=error,
                    execution_time=time.time() - start_time
                )

            # Fill in defaults
            filled_params = {}
            for param_def in self.parameters:
                if param_def.name in kwargs:
                    filled_params[param_def.name] = kwargs[param_def.name]
                elif param_def.default is not None:
                    filled_params[param_def.name] = param_def.default

            # Add extra kwargs that aren't in parameter definitions
            # This allows passing internal parameters like persistent_memory, choice, etc.
            param_names = {p.name for p in self.parameters}
            for key, value in kwargs.items():
                if key not in param_names:
                    filled_params[key] = value

            # Execute function with optional timeout
            if self.timeout is not None:
                # Use ThreadPoolExecutor for timeout support
                with ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(self.function, **filled_params)
                    try:
                        result = future.result(timeout=self.timeout)
                    except FuturesTimeoutError:
                        logger.error(f"Tool '{self.name}' execution timed out after {self.timeout}s")
                        return ToolResult(
                            success=False,
                            error=f"Tool execution timed out after {self.timeout} seconds",
                            execution_time=time.time() - start_time
                        )
            else:
                # No timeout, execute directly
                result = self.function(**filled_params)

            # Normalize result
            if isinstance(result, ToolResult):
                result.execution_time = time.time() - start_time
                return result
            elif isinstance(result, dict) and 'success' in result:
                return ToolResult(
                    success=result.get('success', False),
                    data=result.get('data'),
                    error=result.get('error'),
                    execution_time=time.time() - start_time,
                    metadata=result.get('metadata', {})
                )
            else:
                return ToolResult(
                    success=True,
                    data=result,
                    execution_time=time.time() - start_time
                )

        except Exception as e:
            logger.error(f"Tool '{self.name}' execution failed: {e}")
            return ToolResult(
                success=False,
                error=str(e),
                execution_time=time.time() - start_time
            )


class ToolRegistry:
    """Centralized tool registry with security integration.

    Example:
        >>> registry = ToolRegistry(security_manager)
        >>> registry.register_tool(my_tool)
        >>> result = registry.execute_tool("my_tool", param1="value")
    """

    def __init__(self, security_manager: SecurityManager | None = None):
        """Initialize tool registry.

        Args:
            security_manager: Optional SecurityManager for access control
        """
        self.security = security_manager or SecurityManager(
            permission_level=PermissionLevel.NORMAL,
            use_persistent_audit=False
        )

        self.tools: dict[str, Tool] = {}
        self.categories: dict[str, list[str]] = {}

        logger.info("ToolRegistry initialized")

    def register_tool(self, tool: Tool):
        """Register a tool.

        Args:
            tool: Tool to register
        """
        if tool.name in self.tools:
            logger.warning(f"Tool '{tool.name}' already registered, overwriting")

        self.tools[tool.name] = tool

        # Add to category
        if tool.category not in self.categories:
            self.categories[tool.category] = []
        if tool.name not in self.categories[tool.category]:
            self.categories[tool.category].append(tool.name)

        logger.info(f"Registered tool: {tool.name} (category: {tool.category})")

    def unregister_tool(self, name: str):
        """Unregister a tool.

        Args:
            name: Tool name to remove
        """
        if name in self.tools:
            tool = self.tools[name]
            del self.tools[name]

            # Remove from category
            if tool.category in self.categories:
                self.categories[tool.category].remove(name)

            logger.info(f"Unregistered tool: {name}")

    def get_tool(self, name: str) -> Tool | None:
        """Get tool by name.

        Args:
            name: Tool name

        Returns:
            Tool or None if not found
        """
        return self.tools.get(name)

    def list_tools(self, category: str | None = None) -> list[str]:
        """List available tools.

        Args:
            category: Optional category filter

        Returns:
            List of tool names
        """
        if category:
            return self.categories.get(category, [])
        return list(self.tools.keys())

    def list_categories(self) -> list[str]:
        """List all tool categories.

        Returns:
            List of category names
        """
        return list(self.categories.keys())

    def execute_tool(
        self,
        name: str,
        skip_security: bool = False,
        **kwargs
    ) -> ToolResult:
        """Execute a tool with security checks.

        Args:
            name: Tool name
            skip_security: Skip security validation (DANGEROUS)
            **kwargs: Tool parameters

        Returns:
            ToolResult with execution outcome
        """
        # Check if tool exists
        tool = self.get_tool(name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"Tool '{name}' not found"
            )

        # Security check
        if not skip_security:
            # Check permission level
            if not self.security.has_permission(tool.required_permission):
                error_msg = f"Insufficient permissions for tool '{name}': requires {tool.required_permission.name}"
                logger.warning(error_msg)
                return ToolResult(
                    success=False,
                    error=error_msg
                )

            # Check if dangerous tool requires confirmation
            if tool.dangerous and tool.requires_confirmation:
                logger.warning(f"Dangerous tool '{name}' requires user confirmation")
                # In a real implementation, this would prompt user
                # For now, we just log it

            # Check path-based security (for tools that operate on paths)
            if 'path' in kwargs:
                allowed, reason = self.security.is_allowed(
                    kwargs['path'],
                    tool.required_permission,
                    auto_log=False  # We'll log later in audit section
                )
                if not allowed:
                    error_msg = f"Access denied for tool '{name}': {reason}"
                    logger.warning(error_msg)
                    return ToolResult(success=False, error=error_msg)

        # Execute tool
        logger.info(f"Executing tool: {name}")
        result = tool.execute(**kwargs)

        # Performance logging
        if result.execution_time > 1.0:  # Log slow tools (>1s)
            logger.warning(f"Tool '{name}' took {result.execution_time:.2f}s (slow)")
        else:
            logger.debug(f"Tool '{name}' completed in {result.execution_time:.3f}s")

        # Audit logging (simplified - just log that tool was executed)
        if self.security.audit_logger:
            try:
                if result.success:
                    self.security.audit_logger.log_allowed(
                        permission=tool.required_permission.name,
                        path=str(kwargs.get('path', f"tool:{name}"))
                    )
                else:
                    self.security.audit_logger.log_denied(
                        permission=tool.required_permission.name,
                        path=str(kwargs.get('path', f"tool:{name}")),
                        reason=result.error or "Tool execution failed"
                    )
            except Exception as e:
                logger.debug(f"Audit logging failed: {e}")

        return result

    def get_tool_info(self, name: str) -> dict[str, Any] | None:
        """Get tool information.

        Args:
            name: Tool name

        Returns:
            Tool info dictionary or None
        """
        tool = self.get_tool(name)
        if not tool:
            return None

        return {
            'name': tool.name,
            'description': tool.description,
            'category': tool.category,
            'dangerous': tool.dangerous,
            'requires_confirmation': tool.requires_confirmation,
            'required_permission': tool.required_permission.name,
            'parameters': [
                {
                    'name': p.name,
                    'type': p.type.value,
                    'description': p.description,
                    'required': p.required,
                    'default': p.default
                }
                for p in tool.parameters
            ]
        }

    def search_tools(self, query: str) -> list[str]:
        """Search tools by name or description.

        Args:
            query: Search query

        Returns:
            List of matching tool names
        """
        query_lower = query.lower()
        matches = []

        for name, tool in self.tools.items():
            if (query_lower in name.lower() or
                query_lower in tool.description.lower() or
                query_lower in tool.category.lower()):
                matches.append(name)

        return matches

    def get_stats(self) -> dict[str, Any]:
        """Get registry statistics.

        Returns:
            Statistics dictionary
        """
        return {
            'total_tools': len(self.tools),
            'categories': len(self.categories),
            'tools_by_category': {
                cat: len(tools) for cat, tools in self.categories.items()
            },
            'permission_level': self.security.permission_level.name
        }
