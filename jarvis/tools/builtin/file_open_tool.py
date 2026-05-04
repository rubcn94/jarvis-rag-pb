"""File Open Tool - Opens files with their default application."""

import logging
import os
import subprocess
import sys
from pathlib import Path

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class OpenFileTool(BaseTool):
    """Opens files with their default system application.

    Supports:
    - Full paths: "C:/path/to/file.pdf"
    - Relative paths: "docs/file.md"
    - File names: "RESUMEN.md" (searches current directory and common locations)

    Works cross-platform (Windows/macOS/Linux).
    """

    @property
    def name(self) -> str:
        return "open_file"

    @property
    def description(self) -> str:
        return "Abre archivos con su aplicación por defecto. Busca el archivo si solo se proporciona el nombre."

    def parameters(self) -> list:
        return [
            ToolParameter(
                name="file_path",
                type=ParameterType.STRING,
                description="Ruta del archivo o nombre (ej: 'RESUMEN.md', 'C:/docs/file.pdf')",
                required=True
            ),
            ToolParameter(
                name="search_if_needed",
                type=ParameterType.BOOLEAN,
                description="Buscar archivo si no se encuentra en ruta directa (default: True)",
                required=False,
                default=True
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    @property
    def category(self) -> str:
        return "filesystem"

    def _search_file(self, filename: str) -> str | None:
        """Search for file in common locations.

        Args:
            filename: File name to search for

        Returns:
            Full path if found, None otherwise
        """
        search_locations = [
            Path.cwd(),  # Current directory
            Path.cwd().parent,  # Parent directory
            Path.home() / "Documents",
            Path.home() / "Desktop",
            Path.home() / "Downloads",
        ]

        for location in search_locations:
            if not location.exists():
                continue

            # Direct match
            file_path = location / filename
            if file_path.exists() and file_path.is_file():
                logger.info(f"Found file at: {file_path}")
                return str(file_path.resolve())

            # Search recursively (depth 2 max)
            try:
                for depth1 in location.iterdir():
                    if depth1.is_dir():
                        for depth2 in depth1.iterdir():
                            if depth2.is_file() and depth2.name == filename:
                                logger.info(f"Found file at: {depth2}")
                                return str(depth2.resolve())
            except (PermissionError, OSError):
                continue

        return None

    def _open_file(self, file_path: str) -> ToolResult:
        """Open file with default application.

        Args:
            file_path: Full path to file

        Returns:
            ToolResult
        """
        try:
            file_path_obj = Path(file_path)

            if not file_path_obj.exists():
                return ToolResult(
                    success=False,
                    error=f"Archivo no encontrado: {file_path}"
                )

            if not file_path_obj.is_file():
                return ToolResult(
                    success=False,
                    error=f"La ruta no es un archivo: {file_path}"
                )

            logger.info(f"Opening file: {file_path}")

            # Open with default application
            if sys.platform == 'win32':
                os.startfile(str(file_path_obj))
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', str(file_path_obj)])
            else:  # Linux
                subprocess.Popen(['xdg-open', str(file_path_obj)])

            return ToolResult(
                success=True,
                data={
                    "file_path": str(file_path_obj.resolve()),
                    "file_name": file_path_obj.name,
                    "file_extension": file_path_obj.suffix,
                    "file_size": file_path_obj.stat().st_size
                }
            )

        except Exception as e:
            logger.error(f"Error opening file: {e}")
            return ToolResult(
                success=False,
                error=f"Error abriendo archivo: {str(e)}"
            )

    def execute(self, file_path: str, search_if_needed: bool = True) -> ToolResult:
        """Execute file open.

        Args:
            file_path: File path or name
            search_if_needed: Search if not found directly

        Returns:
            ToolResult
        """
        logger.info(f"open_file: {file_path}")

        # Check if it's a full path
        path_obj = Path(file_path)

        if path_obj.exists() and path_obj.is_file():
            # Direct path exists
            return self._open_file(str(path_obj.resolve()))

        # Search for file if needed
        if search_if_needed:
            found_path = self._search_file(file_path)
            if found_path:
                return self._open_file(found_path)

        # Not found
        return ToolResult(
            success=False,
            error=f"No se encontró el archivo '{file_path}'. Intenta con la ruta completa."
        )
