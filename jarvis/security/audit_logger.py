"""Audit Logger for JARVIS - Persistent logging of security events."""
import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from enum import Enum
from pathlib import Path

logger = logging.getLogger(__name__)


class EventType(Enum):
    """Types of auditable events."""
    FILE_ACCESS = "file_access"
    FILE_WRITE = "file_write"
    FILE_DELETE = "file_delete"
    SYSTEM_ACTION = "system_action"
    SEARCH_QUERY = "search_query"
    INDEX_OPERATION = "index_operation"
    PERMISSION_DENIED = "permission_denied"
    SESSION_START = "session_start"
    SESSION_END = "session_end"


class AuditLogger:
    """Persistent audit logger for JARVIS security events."""

    def __init__(self, db_path: str | None = None):
        """Initialize audit logger.

        Args:
            db_path: Path to SQLite database for audit logs
        """
        if db_path is None:
            security_dir = Path(__file__).parent
            db_path = security_dir / "audit_log.db"

        self.db_path = Path(db_path)
        self._init_database()
        logger.info(f"AuditLogger initialized with database: {self.db_path}")

    def _init_database(self):
        """Initialize SQLite database for audit logs."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Create audit_log table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    user TEXT,
                    path TEXT,
                    operation TEXT,
                    result TEXT NOT NULL,
                    reason TEXT,
                    metadata TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indexes for common queries
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_timestamp
                ON audit_log(timestamp)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_event_type
                ON audit_log(event_type)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_result
                ON audit_log(result)
            """)

            conn.commit()

    @contextmanager
    def _get_connection(self):
        """Get database connection context manager."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def log_event(
        self,
        event_type: EventType,
        result: str,
        path: str | None = None,
        operation: str | None = None,
        user: str | None = None,
        reason: str | None = None,
        metadata: dict | None = None
    ):
        """Log a security event.

        Args:
            event_type: Type of event
            result: Result of operation (ALLOWED, DENIED, etc.)
            path: File/folder path involved
            operation: Operation performed
            user: User who performed operation
            reason: Reason for result (especially for denials)
            metadata: Additional metadata as dict
        """
        timestamp = datetime.now().isoformat()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO audit_log
                (timestamp, event_type, user, path, operation, result, reason, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                timestamp,
                event_type.value,
                user,
                path,
                operation,
                result,
                reason,
                json.dumps(metadata) if metadata else None
            ))

            conn.commit()

        # Also log to Python logger
        log_msg = f"[{result}] {event_type.value}"
        if path:
            log_msg += f" | path={path}"
        if operation:
            log_msg += f" | op={operation}"
        if reason:
            log_msg += f" | reason={reason}"

        if result == "DENIED":
            logger.warning(log_msg)
        else:
            logger.info(log_msg)

    def log_allowed(
        self,
        event_type: EventType,
        path: str | None = None,
        operation: str | None = None,
        metadata: dict | None = None
    ):
        """Log an allowed operation."""
        self.log_event(
            event_type=event_type,
            result="ALLOWED",
            path=path,
            operation=operation,
            metadata=metadata
        )

    def log_denied(
        self,
        event_type: EventType,
        reason: str,
        path: str | None = None,
        operation: str | None = None,
        metadata: dict | None = None
    ):
        """Log a denied operation."""
        self.log_event(
            event_type=event_type,
            result="DENIED",
            path=path,
            operation=operation,
            reason=reason,
            metadata=metadata
        )

    def get_recent_events(
        self,
        limit: int = 100,
        event_type: EventType | None = None,
        result: str | None = None
    ) -> list[dict]:
        """Get recent audit events.

        Args:
            limit: Maximum number of events to return
            event_type: Filter by event type
            result: Filter by result (ALLOWED, DENIED)

        Returns:
            List of event dictionaries
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            query = "SELECT * FROM audit_log WHERE 1=1"
            params = []

            if event_type:
                query += " AND event_type = ?"
                params.append(event_type.value)

            if result:
                query += " AND result = ?"
                params.append(result)

            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)

            cursor.execute(query, params)

            events = []
            for row in cursor.fetchall():
                event = dict(row)
                # Parse metadata JSON
                if event['metadata']:
                    event['metadata'] = json.loads(event['metadata'])
                events.append(event)

            return events

    def get_denied_events(self, limit: int = 100) -> list[dict]:
        """Get recent denied events."""
        return self.get_recent_events(limit=limit, result="DENIED")

    def get_stats(self) -> dict:
        """Get audit statistics.

        Returns:
            Dictionary with statistics
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Total events
            cursor.execute("SELECT COUNT(*) as total FROM audit_log")
            total = cursor.fetchone()['total']

            # Events by result
            cursor.execute("""
                SELECT result, COUNT(*) as count
                FROM audit_log
                GROUP BY result
            """)
            by_result = {row['result']: row['count'] for row in cursor.fetchall()}

            # Events by type
            cursor.execute("""
                SELECT event_type, COUNT(*) as count
                FROM audit_log
                GROUP BY event_type
            """)
            by_type = {row['event_type']: row['count'] for row in cursor.fetchall()}

            # Recent activity (last 24 hours)
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM audit_log
                WHERE timestamp >= datetime('now', '-1 day')
            """)
            last_24h = cursor.fetchone()['count']

            return {
                'total_events': total,
                'by_result': by_result,
                'by_type': by_type,
                'last_24h': last_24h
            }

    def export_to_json(self, output_path: str, days: int = 7):
        """Export audit log to JSON file.

        Args:
            output_path: Path to output JSON file
            days: Number of days to export (default 7)
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                SELECT * FROM audit_log
                WHERE timestamp >= datetime('now', '-' || ? || ' days')
                ORDER BY timestamp DESC
            """, (days,))

            events = []
            for row in cursor.fetchall():
                event = dict(row)
                if event['metadata']:
                    event['metadata'] = json.loads(event['metadata'])
                events.append(event)

        with open(output_path, 'w') as f:
            json.dump(events, f, indent=2)

        logger.info(f"Exported {len(events)} events to {output_path}")

    def clear_old_logs(self, days: int = 90):
        """Clear audit logs older than specified days.

        Args:
            days: Keep logs from last N days (default 90)
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                DELETE FROM audit_log
                WHERE timestamp < datetime('now', '-' || ? || ' days')
            """, (days,))

            deleted = cursor.rowcount
            conn.commit()

        logger.info(f"Deleted {deleted} old audit log entries")

        return deleted


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def get_default_audit_logger() -> AuditLogger:
    """Get default audit logger instance."""
    return AuditLogger()


if __name__ == "__main__":
    # Test the audit logger
    logging.basicConfig(level=logging.INFO)

    audit = AuditLogger()

    print("\n" + "="*80)
    print("AUDIT LOGGER TEST")
    print("="*80 + "\n")

    # Test logging various events
    audit.log_allowed(
        event_type=EventType.FILE_ACCESS,
        path="/path/to/your/project/Documents/test.txt",
        operation="READ"
    )

    audit.log_denied(
        event_type=EventType.FILE_ACCESS,
        path="/path/to/your/project/.ssh/id_rsa",
        operation="READ",
        reason="Denied by credentials: matches pattern '**/.ssh/**'"
    )

    audit.log_allowed(
        event_type=EventType.SEARCH_QUERY,
        operation="SEARCH",
        metadata={"query": "python security best practices", "results": 42}
    )

    audit.log_event(
        event_type=EventType.SESSION_START,
        result="INFO",
        metadata={"session_id": "sess_12345"}
    )

    # Get recent events
    print("\nRecent Events:")
    print("-" * 80)
    events = audit.get_recent_events(limit=10)
    for event in events:
        print(f"[{event['timestamp']}] [{event['result']}] {event['event_type']}")
        if event['path']:
            print(f"  Path: {event['path']}")
        if event['reason']:
            print(f"  Reason: {event['reason']}")
        print()

    # Get statistics
    print("\n" + "="*80)
    print("STATISTICS")
    print("="*80 + "\n")
    stats = audit.get_stats()
    print(f"Total events: {stats['total_events']}")
    print(f"Last 24h: {stats['last_24h']}")
    print("\nBy Result:")
    for result, count in stats['by_result'].items():
        print(f"  {result}: {count}")
    print("\nBy Type:")
    for event_type, count in stats['by_type'].items():
        print(f"  {event_type}: {count}")
