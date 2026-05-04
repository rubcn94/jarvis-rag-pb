"""File operation tools for JARVIS."""
import logging
from datetime import datetime
from pathlib import Path

from jarvis.security import Permission
from jarvis.tools import BaseTool, ToolParameter, ToolResult
from jarvis.tools.tool_registry import ParameterType

logger = logging.getLogger(__name__)

# Maximum file size to read (10 MB default)
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

# Blocked file extensions (executables, binaries)
BLOCKED_EXTENSIONS = {'.exe', '.dll', '.so', '.dylib', '.bin', '.app', '.msi', '.bat', '.cmd', '.ps1'}


def validate_file_path(path: str | Path, allow_dirs: bool = False) -> tuple[bool, str | None, Path | None]:
    """Validate file path for security issues.

    Args:
        path: Path to validate
        allow_dirs: Whether to allow directories (default: False, files only)

    Returns:
        Tuple of (is_valid, error_message, resolved_path)
    """
    try:
        file_path = Path(path).resolve()

        # Check if path exists
        if not file_path.exists():
            return False, f"Path does not exist: {path}", None

        # Check if it's a file or directory
        if not allow_dirs and not file_path.is_file():
            return False, f"Path is not a file: {path}", None

        if allow_dirs and not (file_path.is_file() or file_path.is_dir()):
            return False, f"Path is not a file or directory: {path}", None

        # Check for path traversal attempts
        try:
            # Resolve and check if the path is within allowed paths
            # (This is already handled by SecurityManager, but double-check here)
            _ = file_path.relative_to(Path.cwd())
        except ValueError:
            # Path is outside current working directory - that's OK, SecurityManager will handle it
            pass

        # Check file extension for executables/binaries
        if file_path.is_file() and file_path.suffix.lower() in BLOCKED_EXTENSIONS:
            return False, f"File type not allowed: {file_path.suffix}", None

        # Check file size (only for files)
        if file_path.is_file():
            file_size = file_path.stat().st_size
            if file_size > MAX_FILE_SIZE_BYTES:
                return False, f"File too large: {file_size / 1024 / 1024:.1f} MB (max: {MAX_FILE_SIZE_BYTES / 1024 / 1024:.1f} MB)", None

        return True, None, file_path

    except Exception as e:
        return False, f"Path validation error: {e}", None


class ReadFileTool(BaseTool):
    """Read file contents with security validation."""

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read the contents of a file"

    @property
    def category(self) -> str:
        return "file"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="path",
                type=ParameterType.PATH,
                description="Path to the file to read",
                required=True
            ),
            ToolParameter(
                name="encoding",
                type=ParameterType.STRING,
                description="File encoding (default: utf-8)",
                required=False,
                default="utf-8"
            ),
            ToolParameter(
                name="max_bytes",
                type=ParameterType.INTEGER,
                description="Maximum bytes to read (0 = unlimited)",
                required=False,
                default=0,
                validation=lambda x: x >= 0
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Read file contents.

        Args:
            path: File path to read
            encoding: File encoding (default: utf-8)
            max_bytes: Maximum bytes to read (0 = unlimited)

        Returns:
            ToolResult with file contents or error
        """
        path = kwargs.get('path')
        encoding = kwargs.get('encoding', 'utf-8')
        max_bytes = kwargs.get('max_bytes', 0)

        # Validate file path (security check)
        is_valid, error_msg, file_path = validate_file_path(path, allow_dirs=False)
        if not is_valid:
            logger.warning(f"File validation failed: {error_msg}")
            return self.format_error(error_msg)

        try:

            # Read file
            if max_bytes > 0:
                with open(file_path, 'rb') as f:
                    raw_data = f.read(max_bytes)
                    content = raw_data.decode(encoding, errors='replace')
                    truncated = len(raw_data) == max_bytes
            else:
                with open(file_path, encoding=encoding, errors='replace') as f:
                    content = f.read()
                    truncated = False

            # Get file info
            file_size = file_path.stat().st_size

            return self.format_success(
                data=content,
                metadata={
                    'path': str(file_path.absolute()),
                    'size': file_size,
                    'encoding': encoding,
                    'truncated': truncated,
                    'bytes_read': len(content.encode(encoding))
                }
            )

        except Exception as e:
            logger.error(f"Failed to read file '{path}': {e}")
            return self.format_error(f"Failed to read file: {e}")


class ListDirectoryTool(BaseTool):
    """List directory contents."""

    @property
    def name(self) -> str:
        return "list_directory"

    @property
    def description(self) -> str:
        return "List contents of a directory"

    @property
    def category(self) -> str:
        return "file"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="path",
                type=ParameterType.PATH,
                description="Directory path to list",
                required=True
            ),
            ToolParameter(
                name="pattern",
                type=ParameterType.STRING,
                description="Glob pattern to filter files (e.g., '*.txt')",
                required=False,
                default="*"
            ),
            ToolParameter(
                name="recursive",
                type=ParameterType.BOOLEAN,
                description="Recursively list subdirectories",
                required=False,
                default=False
            ),
            ToolParameter(
                name="include_hidden",
                type=ParameterType.BOOLEAN,
                description="Include hidden files",
                required=False,
                default=False
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """List directory contents.

        Args:
            path: Directory path
            pattern: Glob pattern (default: '*')
            recursive: Recursive listing (default: False)
            include_hidden: Include hidden files (default: False)

        Returns:
            ToolResult with list of files/directories
        """
        path = kwargs.get('path')
        pattern = kwargs.get('pattern', '*')
        recursive = kwargs.get('recursive', False)
        include_hidden = kwargs.get('include_hidden', False)

        # Validate directory path (security check)
        is_valid, error_msg, dir_path = validate_file_path(path, allow_dirs=True)
        if not is_valid:
            logger.warning(f"Directory validation failed: {error_msg}")
            return self.format_error(error_msg)

        # Additional check: must be a directory
        if not dir_path.is_dir():
            return self.format_error(f"Path is not a directory: {path}")

        try:

            # List files
            if recursive:
                items = dir_path.rglob(pattern)
            else:
                items = dir_path.glob(pattern)

            # Build results
            results = []
            for item in items:
                # Skip hidden files if requested
                if not include_hidden and item.name.startswith('.'):
                    continue

                stat = item.stat()
                results.append({
                    'name': item.name,
                    'path': str(item.absolute()),
                    'type': 'directory' if item.is_dir() else 'file',
                    'size': stat.st_size if item.is_file() else 0,
                    'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    'created': datetime.fromtimestamp(stat.st_ctime).isoformat()
                })

            # Sort by name
            results.sort(key=lambda x: x['name'].lower())

            return self.format_success(
                data=results,
                metadata={
                    'path': str(dir_path.absolute()),
                    'pattern': pattern,
                    'recursive': recursive,
                    'count': len(results),
                    'files': sum(1 for r in results if r['type'] == 'file'),
                    'directories': sum(1 for r in results if r['type'] == 'directory')
                }
            )

        except Exception as e:
            logger.error(f"Failed to list directory '{path}': {e}")
            return self.format_error(f"Failed to list directory: {e}")


class GetFileInfoTool(BaseTool):
    """Get file metadata and information."""

    @property
    def name(self) -> str:
        return "get_file_info"

    @property
    def description(self) -> str:
        return "Get detailed information about a file or directory"

    @property
    def category(self) -> str:
        return "file"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="path",
                type=ParameterType.PATH,
                description="Path to file or directory",
                required=True
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Get file information.

        Args:
            path: File or directory path

        Returns:
            ToolResult with file metadata
        """
        path = kwargs.get('path')

        # Validate path (security check)
        is_valid, error_msg, file_path = validate_file_path(path, allow_dirs=True)
        if not is_valid:
            logger.warning(f"Path validation failed: {error_msg}")
            return self.format_error(error_msg)

        try:

            # Get stats
            stat = file_path.stat()

            # Build info
            info = {
                'name': file_path.name,
                'path': str(file_path.absolute()),
                'type': 'directory' if file_path.is_dir() else 'file',
                'size': stat.st_size,
                'size_human': self._format_size(stat.st_size),
                'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'accessed': datetime.fromtimestamp(stat.st_atime).isoformat(),
                'permissions': oct(stat.st_mode)[-3:],
                'is_symlink': file_path.is_symlink()
            }

            # Add file-specific info
            if file_path.is_file():
                info['extension'] = file_path.suffix.lower()
                info['stem'] = file_path.stem

                # Try to detect encoding for text files
                if self._is_text_file(file_path):
                    info['encoding'] = self._detect_encoding(file_path)

            # Add directory-specific info
            elif file_path.is_dir():
                try:
                    contents = list(file_path.iterdir())
                    info['item_count'] = len(contents)
                    info['file_count'] = sum(1 for p in contents if p.is_file())
                    info['dir_count'] = sum(1 for p in contents if p.is_dir())
                except PermissionError:
                    info['item_count'] = 'Permission denied'

            return self.format_success(data=info)

        except Exception as e:
            logger.error(f"Failed to get info for '{path}': {e}")
            return self.format_error(f"Failed to get file info: {e}")

    def _format_size(self, size: int) -> str:
        """Format size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"

    def _is_text_file(self, path: Path) -> bool:
        """Check if file is likely a text file."""
        text_extensions = {
            '.txt', '.md', '.py', '.js', '.json', '.xml', '.html', '.css',
            '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.log',
            '.csv', '.tsv', '.sh', '.bat', '.ps1', '.c', '.cpp', '.h',
            '.java', '.go', '.rs', '.rb', '.php', '.sql'
        }
        return path.suffix.lower() in text_extensions

    def _detect_encoding(self, path: Path) -> str:
        """Simple encoding detection."""
        try:
            with open(path, 'rb') as f:
                raw = f.read(1024)

            # Try UTF-8
            try:
                raw.decode('utf-8')
                return 'utf-8'
            except UnicodeDecodeError:
                pass

            # Try UTF-16
            try:
                raw.decode('utf-16')
                return 'utf-16'
            except UnicodeDecodeError:
                pass

            # Default to latin-1
            return 'latin-1'

        except Exception:
            return 'unknown'
