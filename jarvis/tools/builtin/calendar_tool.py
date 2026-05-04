"""Calendar and reminder management tool for JARVIS."""

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


@dataclass
class Reminder:
    """Reminder data structure."""
    id: str
    title: str
    description: str
    due_date: str  # ISO format
    completed: bool = False
    created_at: str = ""
    priority: str = "medium"  # low, medium, high
    tags: list[str] = None

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if self.tags is None:
            self.tags = []


class CalendarTool(BaseTool):
    """Tool for managing calendar events and reminders."""

    DEFAULT_STORAGE_PATH = Path.home() / ".jarvis" / "reminders.json"

    @property
    def name(self) -> str:
        return "calendar"

    @property
    def description(self) -> str:
        return "Manage calendar events and reminders"

    @property
    def category(self) -> str:
        return "productivity"

    @property
    def required_permission(self) -> Permission:
        return Permission.WRITE  # Write permission for modifying reminders

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation: 'add', 'list', 'complete', 'delete', 'search'",
                required=True
            ),
            ToolParameter(
                name="title",
                type=ParameterType.STRING,
                description="Reminder title",
                required=False
            ),
            ToolParameter(
                name="description",
                type=ParameterType.STRING,
                description="Reminder description",
                required=False
            ),
            ToolParameter(
                name="due_date",
                type=ParameterType.STRING,
                description="Due date (ISO format or relative: '1d', '2h', '30m')",
                required=False
            ),
            ToolParameter(
                name="priority",
                type=ParameterType.STRING,
                description="Priority: 'low', 'medium', 'high'",
                required=False,
                default="medium"
            ),
            ToolParameter(
                name="tags",
                type=ParameterType.LIST,
                description="Tags for categorization",
                required=False
            ),
            ToolParameter(
                name="reminder_id",
                type=ParameterType.STRING,
                description="Reminder ID for operations",
                required=False
            ),
            ToolParameter(
                name="show_completed",
                type=ParameterType.BOOLEAN,
                description="Show completed reminders in list",
                required=False,
                default=False
            ),
            ToolParameter(
                name="filter_priority",
                type=ParameterType.STRING,
                description="Filter by priority",
                required=False
            ),
            ToolParameter(
                name="filter_tag",
                type=ParameterType.STRING,
                description="Filter by tag",
                required=False
            ),
            ToolParameter(
                name="storage_path",
                type=ParameterType.STRING,
                description="Custom storage path",
                required=False
            )
        ]

    def execute(
        self,
        operation: str,
        title: str | None = None,
        description: str | None = None,
        due_date: str | None = None,
        priority: str = "medium",
        tags: list[str] | None = None,
        reminder_id: str | None = None,
        show_completed: bool = False,
        filter_priority: str | None = None,
        filter_tag: str | None = None,
        storage_path: str | None = None
    ) -> ToolResult:
        """
        Execute calendar operation.

        Args:
            operation: Operation to perform
            title: Reminder title
            description: Reminder description
            due_date: Due date (ISO or relative)
            priority: Priority level
            tags: Tags list
            reminder_id: Reminder ID
            show_completed: Show completed items
            filter_priority: Filter by priority
            filter_tag: Filter by tag
            storage_path: Custom storage path

        Returns:
            ToolResult with operation outcome
        """
        try:
            storage = Path(storage_path) if storage_path else self.DEFAULT_STORAGE_PATH

            if operation == "add":
                return self._add_reminder(storage, title, description, due_date, priority, tags)
            elif operation == "list":
                return self._list_reminders(storage, show_completed, filter_priority, filter_tag)
            elif operation == "complete":
                return self._complete_reminder(storage, reminder_id)
            elif operation == "delete":
                return self._delete_reminder(storage, reminder_id)
            elif operation == "search":
                return self._search_reminders(storage, title or "")
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )

        except Exception as e:
            logger.error(f"Calendar operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Calendar operation failed: {str(e)}"
            )

    def _load_reminders(self, storage_path: Path) -> list[Reminder]:
        """Load reminders from storage."""
        if not storage_path.exists():
            storage_path.parent.mkdir(parents=True, exist_ok=True)
            return []

        with open(storage_path, encoding='utf-8') as f:
            data = json.load(f)
            return [Reminder(**item) for item in data]

    def _save_reminders(self, storage_path: Path, reminders: list[Reminder]):
        """Save reminders to storage."""
        storage_path.parent.mkdir(parents=True, exist_ok=True)
        with open(storage_path, 'w', encoding='utf-8') as f:
            json.dump([asdict(r) for r in reminders], f, indent=2, ensure_ascii=False)

    def _parse_due_date(self, due_date_str: str) -> str:
        """Parse due date string (ISO or relative)."""
        # Check if it's a relative date
        if due_date_str.endswith('d'):  # days
            days = int(due_date_str[:-1])
            return (datetime.now() + timedelta(days=days)).isoformat()
        elif due_date_str.endswith('h'):  # hours
            hours = int(due_date_str[:-1])
            return (datetime.now() + timedelta(hours=hours)).isoformat()
        elif due_date_str.endswith('m'):  # minutes
            minutes = int(due_date_str[:-1])
            return (datetime.now() + timedelta(minutes=minutes)).isoformat()
        else:
            # Assume ISO format
            return due_date_str

    def _add_reminder(
        self,
        storage_path: Path,
        title: str | None,
        description: str | None,
        due_date: str | None,
        priority: str,
        tags: list[str] | None
    ) -> ToolResult:
        """Add a new reminder."""
        if not title:
            return ToolResult(
                success=False,
                error="Title is required for adding reminder"
            )

        reminders = self._load_reminders(storage_path)

        # Generate ID
        reminder_id = f"reminder_{len(reminders) + 1}_{datetime.now().strftime('%Y%m%d%H%M%S')}"

        # Parse due date
        due_date_iso = None
        if due_date:
            try:
                due_date_iso = self._parse_due_date(due_date)
            except Exception as e:
                return ToolResult(
                    success=False,
                    error=f"Invalid due date format: {str(e)}"
                )

        # Create reminder
        reminder = Reminder(
            id=reminder_id,
            title=title,
            description=description or "",
            due_date=due_date_iso or datetime.now().isoformat(),
            priority=priority,
            tags=tags or []
        )

        reminders.append(reminder)
        self._save_reminders(storage_path, reminders)

        return ToolResult(
            success=True,
            data={
                "message": f"Reminder added: {title}",
                "reminder_id": reminder_id,
                "reminder": asdict(reminder)
            }
        )

    def _list_reminders(
        self,
        storage_path: Path,
        show_completed: bool,
        filter_priority: str | None,
        filter_tag: str | None
    ) -> ToolResult:
        """List reminders."""
        reminders = self._load_reminders(storage_path)

        # Apply filters
        filtered = reminders
        if not show_completed:
            filtered = [r for r in filtered if not r.completed]
        if filter_priority:
            filtered = [r for r in filtered if r.priority == filter_priority]
        if filter_tag:
            filtered = [r for r in filtered if filter_tag in r.tags]

        # Sort by due date
        filtered.sort(key=lambda r: r.due_date)

        return ToolResult(
            success=True,
            data={
                "message": f"Found {len(filtered)} reminder(s)",
                "count": len(filtered),
                "reminders": [asdict(r) for r in filtered]
            }
        )

    def _complete_reminder(self, storage_path: Path, reminder_id: str | None) -> ToolResult:
        """Mark reminder as completed."""
        if not reminder_id:
            return ToolResult(
                success=False,
                error="Reminder ID is required"
            )

        reminders = self._load_reminders(storage_path)

        for reminder in reminders:
            if reminder.id == reminder_id:
                reminder.completed = True
                self._save_reminders(storage_path, reminders)
                return ToolResult(
                    success=True,
                    data={
                        "message": f"Reminder completed: {reminder.title}",
                        "reminder": asdict(reminder)
                    }
                )

        return ToolResult(
            success=False,
            error=f"Reminder not found: {reminder_id}"
        )

    def _delete_reminder(self, storage_path: Path, reminder_id: str | None) -> ToolResult:
        """Delete a reminder."""
        if not reminder_id:
            return ToolResult(
                success=False,
                error="Reminder ID is required"
            )

        reminders = self._load_reminders(storage_path)
        initial_count = len(reminders)

        reminders = [r for r in reminders if r.id != reminder_id]

        if len(reminders) == initial_count:
            return ToolResult(
                success=False,
                error=f"Reminder not found: {reminder_id}"
            )

        self._save_reminders(storage_path, reminders)

        return ToolResult(
            success=True,
            data={
                "message": f"Reminder deleted: {reminder_id}",
                "deleted_id": reminder_id
            }
        )

    def _search_reminders(self, storage_path: Path, query: str) -> ToolResult:
        """Search reminders by title/description."""
        reminders = self._load_reminders(storage_path)

        query_lower = query.lower()
        results = [
            r for r in reminders
            if query_lower in r.title.lower() or query_lower in r.description.lower()
        ]

        return ToolResult(
            success=True,
            data={
                "message": f"Found {len(results)} matching reminder(s)",
                "count": len(results),
                "reminders": [asdict(r) for r in results]
            }
        )
