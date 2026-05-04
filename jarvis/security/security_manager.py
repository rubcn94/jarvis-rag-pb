"""Security Manager for JARVIS - Controls access to files and operations."""
import fnmatch
import logging
import os
from datetime import datetime
from enum import Enum
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)

# Import AuditLogger (optional dependency)
try:
    from .audit_logger import AuditLogger, EventType
    AUDIT_LOGGER_AVAILABLE = True
except ImportError:
    AUDIT_LOGGER_AVAILABLE = False
    logger.warning("AuditLogger not available - using in-memory logging only")


class Permission(Enum):
    """Permission types for file operations."""
    READ = "read"           # Leer contenido
    SEARCH = "search"       # Buscar archivos (metadata)
    EXECUTE = "execute"     # Abrir/ejecutar
    WRITE = "write"         # Modificar archivos
    DELETE = "delete"       # Eliminar archivos
    SYSTEM = "system"       # Operaciones del sistema


class PermissionLevel(Enum):
    """User permission levels."""
    SAFE = 1        # Solo lectura y búsqueda
    NORMAL = 2      # + Abrir apps, crear archivos
    ELEVATED = 3    # + Modificar, eliminar (con confirmación)
    ADMIN = 4       # Todo (con confirmación siempre)


class SecurityManager:
    """Manages JARVIS security policies and access control."""

    def __init__(
        self,
        deny_list_path: str | None = None,
        allow_list_path: str | None = None,
        permission_level: PermissionLevel = PermissionLevel.NORMAL,
        use_persistent_audit: bool = True
    ):
        """Initialize security manager.

        Args:
            deny_list_path: Path to deny_list.yaml
            allow_list_path: Path to allow_list.yaml
            permission_level: User permission level
            use_persistent_audit: Use persistent AuditLogger (default True)
        """
        # Paths to config files
        if deny_list_path is None:
            security_dir = Path(__file__).parent
            deny_list_path = security_dir / "deny_list.yaml"

        if allow_list_path is None:
            security_dir = Path(__file__).parent
            allow_list_path = security_dir / "allow_list.yaml"

        self.deny_list_path = Path(deny_list_path)
        self.allow_list_path = Path(allow_list_path)

        # Load configurations
        self.deny_list = self.load_deny_list()
        self.allow_list = self.load_allow_list()

        # Permission level
        self.permission_level = permission_level

        # Audit logging
        self.audit_log = []  # In-memory backup
        self.audit_logger = None

        if use_persistent_audit and AUDIT_LOGGER_AVAILABLE:
            try:
                self.audit_logger = AuditLogger()
                logger.info("Persistent audit logging enabled")
            except Exception as e:
                logger.warning(f"Failed to initialize AuditLogger: {e}")
                self.audit_logger = None

        logger.info(f"SecurityManager initialized with permission level: {permission_level.name}")

    def load_deny_list(self) -> dict:
        """Load deny list configuration."""
        try:
            with open(self.deny_list_path, encoding='utf-8') as f:
                config = yaml.safe_load(f)
            logger.info(f"Loaded deny list: {len(config)} categories")
            return config
        except Exception as e:
            logger.error(f"Failed to load deny list: {e}")
            return {}

    def load_allow_list(self) -> dict:
        """Load allow list configuration."""
        try:
            with open(self.allow_list_path, encoding='utf-8') as f:
                config = yaml.safe_load(f)
            logger.info(f"Loaded allow list: {len(config.get('indexed_paths', {}))} indexed paths")
            return config
        except Exception as e:
            logger.error(f"Failed to load allow list: {e}")
            return {}

    def is_allowed(
        self,
        path: str,
        operation: Permission,
        auto_log: bool = True
    ) -> tuple[bool, str | None]:
        """Check if operation on path is allowed.

        Args:
            path: File/folder path to check
            operation: Operation to perform
            auto_log: Automatically log to audit log

        Returns:
            Tuple of (is_allowed: bool, reason: Optional[str])
        """
        try:
            path_obj = Path(path).resolve()
        except Exception as e:
            reason = f"Invalid path: {e}"
            if auto_log:
                self.log_denied(path, operation, reason)
            return False, reason

        # 1. Check deny list first (PRIORITY)
        is_denied, deny_reason = self.is_denied(path_obj)
        if is_denied:
            if auto_log:
                self.log_denied(str(path_obj), operation, deny_reason)
            return False, deny_reason

        # 2. Check permission level for operation
        if not self.has_permission(operation):
            reason = f"Insufficient permissions: {self.permission_level.name} < required for {operation.value}"
            if auto_log:
                self.log_denied(str(path_obj), operation, reason)
            return False, reason

        # 3. For READ operations, check if path is in allow list (for indexing)
        if operation == Permission.READ:
            if not self.is_in_indexed_paths(path_obj):
                reason = "Path not in indexed_paths (allow list)"
                # Note: This is not a hard denial, just means it won't be indexed
                # For now, we allow reading but log it
                logger.debug(f"Path {path_obj} not in allow list but READ allowed")

        # 4. Log and allow
        if auto_log:
            self.log_allowed(str(path_obj), operation)

        return True, None

    def is_denied(self, path: Path) -> tuple[bool, str | None]:
        """Check if path matches any deny pattern.

        Returns:
            Tuple of (is_denied: bool, reason: Optional[str])
        """
        # Check whitelist override first
        whitelist = self.deny_list.get('config', {}).get('whitelist_override', [])
        for pattern in whitelist:
            if self._matches_pattern(path, pattern):
                return False, None

        # Check all deny categories
        for category, config in self.deny_list.items():
            if category in ['config', 'version', 'last_updated']:
                continue

            # Skip if not a dict (metadata fields)
            if not isinstance(config, dict):
                continue

            # Skip if disabled
            if not config.get('enabled', True):
                continue

            patterns = config.get('patterns', [])
            for pattern in patterns:
                if self._matches_pattern(path, pattern):
                    reason = f"Denied by {category}: matches pattern '{pattern}'"
                    return True, reason

        return False, None

    def is_in_indexed_paths(self, path: Path) -> bool:
        """Check if path is in any indexed path from allow list."""
        indexed_paths = self.allow_list.get('indexed_paths', {})

        for category, paths in indexed_paths.items():
            if isinstance(paths, list):
                for path_config in paths:
                    allowed_path = Path(path_config.get('path', '')).resolve()

                    # Check if path is inside allowed_path
                    try:
                        path.relative_to(allowed_path)
                        return True
                    except ValueError:
                        continue

        return False

    def is_in_searchable_paths(self, path: Path) -> bool:
        """Check if path is in searchable paths (Everything/Ripgrep)."""
        searchable = self.allow_list.get('searchable_paths', {})

        for category, paths in searchable.items():
            if isinstance(paths, list):
                for path_config in paths:
                    allowed_path = path_config.get('path', '')

                    # Handle wildcards (e.g., "/path/to/your/project/**")
                    if '**' in allowed_path or '*' in allowed_path:
                        if fnmatch.fnmatch(str(path), allowed_path.replace('/', os.sep)):
                            return True
                    else:
                        allowed_path_obj = Path(allowed_path).resolve()
                        try:
                            path.relative_to(allowed_path_obj)
                            return True
                        except ValueError:
                            continue

        return False

    def has_permission(self, operation: Permission) -> bool:
        """Check if current permission level allows operation."""
        level = self.permission_level.value

        if operation == Permission.READ or operation == Permission.SEARCH:
            return level >= PermissionLevel.SAFE.value

        if operation == Permission.EXECUTE:
            return level >= PermissionLevel.NORMAL.value

        if operation == Permission.WRITE:
            return level >= PermissionLevel.ELEVATED.value

        if operation == Permission.DELETE or operation == Permission.SYSTEM:
            return level >= PermissionLevel.ADMIN.value

        return False

    def requires_confirmation(self, operation: Permission) -> bool:
        """Check if operation requires user confirmation."""
        if operation in [Permission.WRITE, Permission.DELETE, Permission.SYSTEM]:
            return True
        return False

    def get_indexable_file_types(self) -> list[str]:
        """Get list of indexable file extensions."""
        types = []
        indexable_types = self.allow_list.get('indexable_types', {})

        for category, config in indexable_types.items():
            if config.get('enabled', True):
                types.extend(config.get('extensions', []))

        return types

    def is_file_too_large(self, path: Path, category: str = 'documents') -> bool:
        """Check if file exceeds size limit for its category."""
        if not path.exists() or not path.is_file():
            return False

        indexable_types = self.allow_list.get('indexable_types', {})
        config = indexable_types.get(category, {})
        max_size_mb = config.get('max_size_mb', 50)

        size_mb = path.stat().st_size / (1024 * 1024)
        return size_mb > max_size_mb

    def _matches_pattern(self, path: Path, pattern: str) -> bool:
        """Check if path matches glob pattern."""
        # Convert path to string with forward slashes for consistency
        path_str = str(path).replace('\\', '/')

        # Convert pattern to use forward slashes
        pattern = pattern.replace('\\', '/')

        # Use fnmatch for glob-style matching
        return fnmatch.fnmatch(path_str, pattern)

    def log_denied(self, path: str, operation: Permission, reason: str):
        """Log denied operation."""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'path': path,
            'operation': operation.value,
            'result': 'DENIED',
            'reason': reason
        }
        self.audit_log.append(entry)
        logger.warning(f"[DENIED] {operation.value} on {path} - {reason}")

        # Also log to persistent AuditLogger if available
        if self.audit_logger:
            event_type = EventType.PERMISSION_DENIED
            if operation == Permission.READ:
                event_type = EventType.FILE_ACCESS
            elif operation == Permission.WRITE:
                event_type = EventType.FILE_WRITE
            elif operation == Permission.DELETE:
                event_type = EventType.FILE_DELETE
            elif operation == Permission.SYSTEM:
                event_type = EventType.SYSTEM_ACTION
            elif operation == Permission.SEARCH:
                event_type = EventType.SEARCH_QUERY

            self.audit_logger.log_denied(
                event_type=event_type,
                path=path,
                operation=operation.value,
                reason=reason
            )

    def log_allowed(self, path: str, operation: Permission):
        """Log allowed operation."""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'path': path,
            'operation': operation.value,
            'result': 'ALLOWED'
        }
        self.audit_log.append(entry)
        logger.debug(f"[ALLOWED] {operation.value} on {path}")

        # Also log to persistent AuditLogger if available
        if self.audit_logger:
            event_type = EventType.FILE_ACCESS
            if operation == Permission.WRITE:
                event_type = EventType.FILE_WRITE
            elif operation == Permission.DELETE:
                event_type = EventType.FILE_DELETE
            elif operation == Permission.SYSTEM:
                event_type = EventType.SYSTEM_ACTION
            elif operation == Permission.SEARCH:
                event_type = EventType.SEARCH_QUERY

            self.audit_logger.log_allowed(
                event_type=event_type,
                path=path,
                operation=operation.value
            )

    def get_audit_log(self, limit: int = 100) -> list[dict]:
        """Get recent audit log entries.

        Args:
            limit: Maximum number of entries to return

        Returns:
            List of audit log entries
        """
        return self.audit_log[-limit:]

    def export_audit_log(self, output_path: str):
        """Export audit log to file.

        Args:
            output_path: Path to export file (JSON format)
        """
        import json

        with open(output_path, 'w') as f:
            json.dump(self.audit_log, f, indent=2)

        logger.info(f"Exported {len(self.audit_log)} audit entries to {output_path}")

    def get_stats(self) -> dict:
        """Get security statistics."""
        total = len(self.audit_log)
        allowed = sum(1 for e in self.audit_log if e['result'] == 'ALLOWED')
        denied = sum(1 for e in self.audit_log if e['result'] == 'DENIED')

        return {
            'total_operations': total,
            'allowed': allowed,
            'denied': denied,
            'permission_level': self.permission_level.name,
            'deny_categories': len(self.deny_list) - 1,  # -1 for config
            'indexed_paths': len(self.allow_list.get('indexed_paths', {}))
        }


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def get_default_security_manager() -> SecurityManager:
    """Get default security manager instance."""
    return SecurityManager(permission_level=PermissionLevel.NORMAL)


if __name__ == "__main__":
    # Test the security manager
    logging.basicConfig(level=logging.DEBUG)

    sm = SecurityManager()

    # Test cases
    test_paths = [
        ("/path/to/your/project/Documents/test.txt", Permission.READ),
        ("/path/to/your/project/.ssh/id_rsa", Permission.READ),
        ("C:/Windows/System32/cmd.exe", Permission.EXECUTE),
        ("/path/to/your/project/Proyectos/RAG/README.md", Permission.READ),
        ("/path/to/your/project/AppData/Local/Google/Chrome/User Data/Default/Cookies", Permission.READ),
    ]

    print("\n" + "="*80)
    print("SECURITY MANAGER TEST")
    print("="*80 + "\n")

    for path, operation in test_paths:
        allowed, reason = sm.is_allowed(path, operation, auto_log=True)
        status = "[OK]" if allowed else "[DENIED]"
        print(f"{status} {operation.value:10s} {path}")
        if reason:
            print(f"         Reason: {reason}")
        print()

    # Print stats
    print("\n" + "="*80)
    print("STATISTICS")
    print("="*80 + "\n")
    stats = sm.get_stats()
    for key, value in stats.items():
        print(f"{key:20s}: {value}")
