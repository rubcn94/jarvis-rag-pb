"""Directory search tool for finding folders by name across the filesystem."""

import logging
import os
import signal
from pathlib import Path

from ...discovery.path_indexer import PathIndexer
from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class TimeoutError(Exception):
    """Raised when search times out."""
    pass


def timeout_handler(signum, frame):
    """Handler for timeout signal."""
    raise TimeoutError("Search timed out")


class FindDirectoryTool(BaseTool):
    """Tool for finding directories by name across the filesystem.

    Uses PathIndexer for instant lookups via cached filesystem index.
    Falls back to real-time search if index is not available.
    """

    def __init__(self):
        """Initialize with PathIndexer."""
        super().__init__()
        # Initialize PathIndexer with cached index
        self.path_indexer = PathIndexer()
        # Trigger background indexing if cache is stale/missing
        self.path_indexer.index_filesystem()
        logger.info(f"FindDirectoryTool initialized with {self.path_indexer.get_stats()['total_names']} indexed directories")

        # Frequently accessed directories (alias cache)
        self.alias_cache = self._build_alias_cache()

    @property
    def name(self) -> str:
        return "find_directory"

    @property
    def description(self) -> str:
        return "Busca carpetas/directorios por nombre en el sistema. Encuentra ubicaciones de proyectos dinámicamente."

    def parameters(self) -> list:
        return [
            ToolParameter(
                name="directory_name",
                type=ParameterType.STRING,
                description="Nombre de la carpeta a buscar (ej: 'GymTracker', 'RAG', 'proyectos')",
                required=True
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Número máximo de resultados (default: 5)",
                required=False,
                default=5
            ),
            ToolParameter(
                name="search_depth",
                type=ParameterType.INTEGER,
                description="Profundidad máxima de búsqueda (default: 2)",
                required=False,
                default=2
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    @property
    def category(self) -> str:
        return "filesystem"

    def _build_alias_cache(self) -> dict[str, str]:
        """Build cache of frequently accessed directories.

        Returns:
            Dict mapping alias names to directory paths
        """
        cache = {}
        user_profile = os.environ.get('USERPROFILE', '')

        # Common aliases (Windows paths)
        if os.name == 'nt' and user_profile:
            # Define common directory names to search for (portable)
            common_dir_names = {
                'rag': ['RAG', 'rag'],
                'proyectos': ['Proyectos', 'proyectos', 'Projects', 'projects'],
                'gym': ['Gym', 'gym', 'GymTracker', 'gymtracker'],
                'sec+': ['Sec+', 'Security+', 'SecurityPlus']
            }

            # Search common locations
            search_paths = [
                user_profile,
                os.path.join(user_profile, 'Proyectos'),
                os.path.join(user_profile, 'Projects'),
                os.path.join(user_profile, 'Documents'),
                os.path.join(user_profile, 'Desktop')
            ]

            # Add additional drives if they exist
            for drive in ['C:\\', 'D:\\', 'E:\\']:
                for subdir in ['Proyectos', 'Projects', 'Recursos', 'Resources']:
                    search_paths.append(os.path.join(drive, subdir))

            # Build cache by searching
            for alias, dir_names in common_dir_names.items():
                for search_path in search_paths:
                    if not os.path.exists(search_path):
                        continue
                    for dir_name in dir_names:
                        full_path = os.path.join(search_path, dir_name)
                        if os.path.exists(full_path):
                            cache[alias.lower()] = full_path
                            break
                    if alias.lower() in cache:
                        break

            # Add standard Windows directories (always available)
            cache['documents'] = os.path.join(user_profile, 'Documents')
            cache['desktop'] = os.path.join(user_profile, 'Desktop')
            cache['downloads'] = os.path.join(user_profile, 'Downloads')

        logger.debug(f"Built alias cache with {len(cache)} entries")
        return cache

    def _get_search_roots(self) -> list[str]:
        """Get list of root directories to search.

        Returns:
            List of directory paths to search
        """
        roots = []

        # User directories (high priority)
        if os.name == 'nt':  # Windows
            user_profile = os.environ.get('USERPROFILE', '')

            if user_profile:
                roots.extend([
                    os.path.join(user_profile, 'Documents'),
                    os.path.join(user_profile, 'Desktop'),
                    os.path.join(user_profile, 'Downloads'),
                    user_profile
                ])

            # Detect all available drives dynamically
            import string
            for drive_letter in string.ascii_uppercase:
                drive = f'{drive_letter}:\\'
                if os.path.exists(drive):
                    # Add common project locations on each drive
                    roots.extend([
                        os.path.join(drive, 'Proyectos'),
                        os.path.join(drive, 'Projects'),
                        os.path.join(drive, 'Recursos'),
                        os.path.join(drive, 'Resources'),
                        os.path.join(drive, 'Users'),
                        drive
                    ])
        else:  # Unix-like
            home = os.path.expanduser('~')
            roots.extend([
                os.path.join(home, 'Documents'),
                os.path.join(home, 'Desktop'),
                os.path.join(home, 'Downloads'),
                home,
                '/home',
                '/'
            ])

        # Filter to only existing paths (removes duplicates and non-existent)
        return [r for r in roots if os.path.exists(r)]

    def _search_directory(
        self,
        root: str,
        target_name: str,
        max_depth: int,
        current_depth: int = 0,
        results: list[str] | None = None,
        max_results: int = 5
    ) -> list[str]:
        """Recursively search for directory.

        Args:
            root: Root directory to search from
            target_name: Target directory name (case-insensitive)
            max_depth: Maximum search depth
            current_depth: Current depth level
            results: Accumulated results
            max_results: Stop after finding this many results

        Returns:
            List of matching directory paths
        """
        if results is None:
            results = []

        # Stop if we've found enough results
        if len(results) >= max_results:
            return results

        # Stop if max depth reached
        if current_depth >= max_depth:
            return results

        try:
            # Iterate through directory contents
            for entry in os.scandir(root):
                # Skip if we have enough results
                if len(results) >= max_results:
                    break

                try:
                    if entry.is_dir(follow_symlinks=False):
                        # Check if this directory matches
                        if entry.name.lower() == target_name.lower():
                            results.append(entry.path)
                            logger.info(f"Found match: {entry.path}")

                        # Recurse into subdirectory
                        # Skip common system/hidden directories
                        skip_dirs = {
                            '$recycle.bin', 'system volume information',
                            'windows', 'program files', 'program files (x86)',
                            'programdata', 'appdata', 'node_modules',
                            '.git', '.vscode', '__pycache__', '.cache'
                        }

                        if entry.name.lower() not in skip_dirs:
                            self._search_directory(
                                entry.path,
                                target_name,
                                max_depth,
                                current_depth + 1,
                                results,
                                max_results
                            )

                except (PermissionError, OSError):
                    # Skip directories we can't access
                    continue

        except (PermissionError, OSError) as e:
            logger.debug(f"Cannot access {root}: {e}")

        return results

    def execute(
        self,
        directory_name: str,
        max_results: int = 5,
        search_depth: int = 2
    ) -> ToolResult:
        """Find directory by name.

        Args:
            directory_name: Name of directory to find
            max_results: Maximum number of results
            search_depth: Maximum search depth (only used for fallback)

        Returns:
            ToolResult with found directories
        """
        try:
            logger.info(f"Searching for directory: {directory_name}")

            # Check alias cache first (instant)
            alias_match = self.alias_cache.get(directory_name.lower())
            if alias_match and os.path.exists(alias_match):
                logger.info(f"Found via alias cache: {alias_match}")
                return ToolResult(
                    success=True,
                    data={
                        "query": directory_name,
                        "matches": [alias_match],
                        "count": 1,
                        "source": "alias_cache"
                    }
                )

            # Try PathIndexer second (instant lookup)
            indexed_results = self.path_indexer.find_directory(directory_name, max_results=max_results)

            if indexed_results:
                logger.info(f"Found {len(indexed_results)} results via PathIndexer")

                # Deduplicate by canonical path
                seen = set()
                unique_results = []
                for path_str in indexed_results:
                    try:
                        canonical = str(Path(path_str).resolve())
                        if canonical not in seen:
                            seen.add(canonical)
                            unique_results.append(path_str)
                    except:
                        # If resolve fails, use original path
                        if path_str not in seen:
                            seen.add(path_str)
                            unique_results.append(path_str)

                return ToolResult(
                    success=True,
                    data={
                        "query": directory_name,
                        "matches": unique_results[:max_results],
                        "count": len(unique_results[:max_results]),
                        "source": "indexed"
                    }
                )

            # Fallback to real-time search if index didn't find anything
            logger.info("No indexed results, falling back to real-time search (max 5 seconds)")
            search_roots = self._get_search_roots()

            all_results = []

            # Set timeout for search (Windows doesn't support signal.SIGALRM, use threading)
            import threading
            timeout_seconds = 5
            search_completed = threading.Event()

            def search_with_timeout():
                nonlocal all_results
                try:
                    for root in search_roots:
                        if len(all_results) >= max_results or search_completed.is_set():
                            break

                        logger.debug(f"Searching from: {root}")
                        results = self._search_directory(
                            root,
                            directory_name,
                            search_depth,
                            results=all_results,
                            max_results=max_results
                        )
                finally:
                    search_completed.set()

            search_thread = threading.Thread(target=search_with_timeout)
            search_thread.daemon = True
            search_thread.start()
            search_thread.join(timeout=timeout_seconds)

            search_completed.set()  # Signal thread to stop

            if all_results:
                return ToolResult(
                    success=True,
                    data={
                        "query": directory_name,
                        "matches": all_results,
                        "count": len(all_results),
                        "source": "realtime"
                    }
                )
            else:
                return ToolResult(
                    success=False,
                    error=f"No se encontró la carpeta '{directory_name}' (búsqueda limitada a {timeout_seconds}s)"
                )

        except Exception as e:
            logger.error(f"Error searching for directory: {e}")
            return ToolResult(
                success=False,
                error=f"Error buscando carpeta: {str(e)}"
            )
