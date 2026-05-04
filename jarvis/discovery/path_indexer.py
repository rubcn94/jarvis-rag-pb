"""Path Indexer - Indexes filesystem for fast directory lookups.

Creates an index of directories for instant search across the entire PC.
"""

import json
import logging
import os
import threading
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class PathIndexer:
    """Indexes filesystem directories for fast lookups."""

    def __init__(self, cache_path: str | None = None, max_depth: int = 5):
        """Initialize path indexer.

        Args:
            cache_path: Path to cache file (default: ~/.jarvis/path_index.json)
            max_depth: Maximum directory depth to index
        """
        if cache_path is None:
            cache_dir = Path.home() / '.jarvis'
            cache_dir.mkdir(exist_ok=True)
            cache_path = str(cache_dir / 'path_index.json')

        self.cache_path = cache_path
        self.max_depth = max_depth
        self.index: dict[str, list[str]] = {}  # name_lower -> list of paths
        self.last_indexed: datetime | None = None
        self._load_cache()

        # Skip patterns (system/junk folders)
        self.skip_patterns = {
            'node_modules', '__pycache__', '.git', '.svn', '.hg',
            'venv', 'env', 'virtualenv', '.venv',
            'Windows', 'System32', 'SysWOW64', 'WinSxS',
            'AppData/Local/Temp', 'AppData/Local/Microsoft',
            '$Recycle.Bin', 'System Volume Information',
            'ProgramData', 'Recovery',
        }

    def index_filesystem(self, roots: list[Path] | None = None, force_refresh: bool = False, background: bool = None):
        """Index filesystem directories.

        Args:
            roots: Root directories to index (default: auto-detect)
            force_refresh: Force re-index even if cache exists
            background: Run in background thread. If None, auto-decide:
                        - background=False if index is empty (first run)
                        - background=True if index exists (refresh)
        """
        # Auto-decide background behavior
        if background is None:
            # If we have no index and no cache, do synchronous first-time indexing
            background = bool(self.index)

        if self.index and not force_refresh:
            logger.info(f"Using cached index ({len(self.index)} directories)")
            return

        if roots is None:
            roots = self._get_default_roots()

        logger.info(f"Indexing filesystem from {len(roots)} roots... (background={background})")

        if background:
            # Index in background thread to not block
            thread = threading.Thread(target=self._index_directories, args=(roots,))
            thread.daemon = True
            thread.start()
        else:
            # Index synchronously (for first-time or testing)
            logger.info("Performing synchronous indexing (first run)...")
            self._index_directories(roots)

    def _get_default_roots(self) -> list[Path]:
        """Get default root directories to index based on OS."""
        roots = []

        # Home directory
        roots.append(Path.home())

        # OS-specific roots
        if os.name == 'nt':  # Windows
            # Get all drive letters
            import string
            for letter in string.ascii_uppercase:
                drive = Path(f"{letter}:/")
                if drive.exists():
                    # Add common directories on each drive
                    for subdir in ['Users', 'Projects', 'Proyectos', 'Dev', 'Code']:
                        path = drive / subdir
                        if path.exists():
                            roots.append(path)
        else:  # Linux/macOS
            roots.extend([
                Path('/home'),
                Path('/Users'),
                Path('/opt'),
                Path('/usr/local'),
            ])

        return [r for r in roots if r.exists()]

    def _index_directories(self, roots: list[Path]):
        """Index directories (runs in background thread)."""
        indexed_count = 0
        start_time = datetime.now()

        for root in roots:
            try:
                indexed_count += self._index_tree(root, depth=0)
            except Exception as e:
                logger.error(f"Error indexing {root}: {e}")

        self.last_indexed = datetime.now()
        elapsed = (datetime.now() - start_time).total_seconds()

        logger.info(f"Indexed {indexed_count} directories in {elapsed:.2f}s")
        self._save_cache()

    def _index_tree(self, path: Path, depth: int) -> int:
        """Recursively index directory tree.

        Args:
            path: Directory to index
            depth: Current depth

        Returns:
            Number of directories indexed
        """
        if depth > self.max_depth:
            return 0

        # Skip patterns
        if any(skip in str(path) for skip in self.skip_patterns):
            return 0

        indexed = 0

        try:
            for entry in path.iterdir():
                if not entry.is_dir():
                    continue

                # Skip hidden directories (except .config, etc)
                if entry.name.startswith('.') and entry.name not in ['.config', '.local', '.cache']:
                    continue

                # Add to index
                name_lower = entry.name.lower()
                if name_lower not in self.index:
                    self.index[name_lower] = []

                # Store canonical path
                canonical = str(entry.resolve())
                if canonical not in self.index[name_lower]:
                    self.index[name_lower].append(canonical)
                    indexed += 1

                # Recurse
                indexed += self._index_tree(entry, depth + 1)

        except (PermissionError, OSError) as e:
            logger.debug(f"Cannot access {path}: {e}")

        return indexed

    def find_directory(self, name: str, max_results: int = 10) -> list[str]:
        """Find directories by name.

        Args:
            name: Directory name to search for (case-insensitive)
            max_results: Maximum number of results to return

        Returns:
            List of matching directory paths
        """
        name_lower = name.lower()
        matches = []

        # Exact match first
        if name_lower in self.index:
            matches.extend(self.index[name_lower][:max_results])

        # Partial matches
        if len(matches) < max_results:
            for dir_name, paths in self.index.items():
                if name_lower in dir_name and dir_name != name_lower:
                    for path in paths:
                        if path not in matches:
                            matches.append(path)
                            if len(matches) >= max_results:
                                break
                if len(matches) >= max_results:
                    break

        return matches

    def _load_cache(self):
        """Load cached index from file."""
        if not Path(self.cache_path).exists():
            return

        try:
            with open(self.cache_path, encoding='utf-8') as f:
                data = json.load(f)
                self.index = data.get('index', {})
                last_indexed_str = data.get('last_indexed')
                if last_indexed_str:
                    self.last_indexed = datetime.fromisoformat(last_indexed_str)

            logger.debug(f"Loaded index with {len(self.index)} directories")
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")

    def _save_cache(self):
        """Save index to cache file."""
        try:
            data = {
                'index': self.index,
                'last_indexed': self.last_indexed.isoformat() if self.last_indexed else None,
            }

            with open(self.cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)

            logger.debug(f"Saved index with {len(self.index)} directories")
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")

    def get_stats(self) -> dict:
        """Get statistics about the index.

        Returns:
            Dict with statistics
        """
        total_paths = sum(len(paths) for paths in self.index.values())

        return {
            "total_names": len(self.index),
            "total_paths": total_paths,
            "last_indexed": self.last_indexed.isoformat() if self.last_indexed else None,
            "cached": Path(self.cache_path).exists()
        }
