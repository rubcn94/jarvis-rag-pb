"""File operations tool."""
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class FileTool:
    """Safe file operations."""

    def __init__(self, validator=None):
        """
        Initialize file tool.

        Args:
            validator: SecurityValidator instance
        """
        self.validator = validator

    def read_file(self, file_path: str, max_lines: int = None) -> dict[str, Any]:
        """
        Read file content.

        Args:
            file_path: Path to file
            max_lines: Maximum lines to read (None = all)

        Returns:
            {
                "success": bool,
                "content": str,
                "lines": int,
                "error": str (if failed)
            }
        """
        # Validate path
        if self.validator and not self.validator.is_path_safe(file_path):
            return {
                "success": False,
                "content": "",
                "lines": 0,
                "error": "Acceso bloqueado: ruta sensible"
            }

        try:
            path = Path(file_path)
            if not path.exists():
                return {
                    "success": False,
                    "content": "",
                    "lines": 0,
                    "error": f"Archivo no encontrado: {file_path}"
                }

            if not path.is_file():
                return {
                    "success": False,
                    "content": "",
                    "lines": 0,
                    "error": f"No es un archivo: {file_path}"
                }

            with open(path, encoding='utf-8') as f:
                if max_lines:
                    lines = [f.readline() for _ in range(max_lines)]
                    content = ''.join(lines)
                else:
                    content = f.read()

            logger.info(f"Read file: {file_path}")
            return {
                "success": True,
                "content": content,
                "lines": content.count('\n') + 1,
            }

        except Exception as e:
            logger.error(f"Failed to read file: {e}")
            return {
                "success": False,
                "content": "",
                "lines": 0,
                "error": str(e)
            }

    def list_directory(self, dir_path: str = ".", pattern: str = "*") -> dict[str, Any]:
        """
        List directory contents.

        Args:
            dir_path: Directory path
            pattern: Glob pattern (e.g., "*.txt")

        Returns:
            {
                "success": bool,
                "files": List[str],
                "directories": List[str],
                "error": str (if failed)
            }
        """
        try:
            path = Path(dir_path)
            if not path.exists():
                return {
                    "success": False,
                    "files": [],
                    "directories": [],
                    "error": f"Directorio no encontrado: {dir_path}"
                }

            if not path.is_dir():
                return {
                    "success": False,
                    "files": [],
                    "directories": [],
                    "error": f"No es un directorio: {dir_path}"
                }

            items = list(path.glob(pattern))
            files = [str(p) for p in items if p.is_file()]
            directories = [str(p) for p in items if p.is_dir()]

            logger.info(f"Listed directory: {dir_path} ({len(files)} files, {len(directories)} dirs)")
            return {
                "success": True,
                "files": files,
                "directories": directories,
            }

        except Exception as e:
            logger.error(f"Failed to list directory: {e}")
            return {
                "success": False,
                "files": [],
                "directories": [],
                "error": str(e)
            }

    def get_file_info(self, file_path: str) -> dict[str, Any]:
        """
        Get file metadata.

        Args:
            file_path: Path to file

        Returns:
            File info dict
        """
        try:
            path = Path(file_path)
            if not path.exists():
                return {
                    "success": False,
                    "error": f"Archivo no encontrado: {file_path}"
                }

            stat = path.stat()
            return {
                "success": True,
                "path": str(path.absolute()),
                "name": path.name,
                "size_bytes": stat.st_size,
                "size_kb": stat.st_size / 1024,
                "size_mb": stat.st_size / (1024 * 1024),
                "is_file": path.is_file(),
                "is_directory": path.is_dir(),
                "created": stat.st_ctime,
                "modified": stat.st_mtime,
            }

        except Exception as e:
            logger.error(f"Failed to get file info: {e}")
            return {
                "success": False,
                "error": str(e)
            }
