"""Global Search - Unified API for metadata and content search with security."""
import logging
from enum import Enum
from pathlib import Path

from jarvis.security import Permission, PermissionLevel, SecurityManager

from .content_search import ContentSearch
from .metadata_search import MetadataSearch

logger = logging.getLogger(__name__)


class SearchMode(Enum):
    """Search mode types."""
    METADATA = "metadata"  # Search by filename, path, metadata
    CONTENT = "content"    # Search inside file contents
    HYBRID = "hybrid"      # Combine metadata and content search


class GlobalSearch:
    """Unified search API with security integration.

    Combines metadata search (Everything/glob) and content search (Ripgrep/regex)
    with SecurityManager integration for access control.

    Example:
        >>> from jarvis.search import GlobalSearch
        >>> from jarvis.security import PermissionLevel
        >>>
        >>> # Create search engine with security
        >>> search = GlobalSearch(permission_level=PermissionLevel.NORMAL)
        >>>
        >>> # Search by filename
        >>> results = search.search(
        ...     query="README",
        ...     mode=SearchMode.METADATA
        ... )
        >>>
        >>> # Search file contents
        >>> results = search.search(
        ...     query="SecurityManager",
        ...     mode=SearchMode.CONTENT
        ... )
        >>>
        >>> # Hybrid search (filename + content)
        >>> results = search.search(
        ...     query="config",
        ...     mode=SearchMode.HYBRID
        ... )
    """

    def __init__(
        self,
        security_manager: SecurityManager | None = None,
        permission_level: PermissionLevel | None = None
    ):
        """Initialize global search engine.

        Args:
            security_manager: Optional SecurityManager instance
            permission_level: Permission level if creating new SecurityManager
        """
        # Initialize security
        if security_manager is not None:
            self.security = security_manager
        else:
            level = permission_level or PermissionLevel.NORMAL
            self.security = SecurityManager(
                permission_level=level,
                use_persistent_audit=False  # Use in-memory for search
            )

        # Initialize search engines
        self.metadata_search = MetadataSearch()
        self.content_search = ContentSearch()

        logger.info(f"GlobalSearch initialized with permission level: {self.security.permission_level.name}")

    def search(
        self,
        query: str,
        mode: SearchMode = SearchMode.HYBRID,
        path: str | None = None,
        extensions: list[str] | None = None,
        case_sensitive: bool = False,
        max_results: int = 100,
        include_context: bool = False,
        **kwargs
    ) -> list[dict]:
        """Unified search interface.

        Args:
            query: Search query (filename pattern or content pattern)
            mode: Search mode (METADATA, CONTENT, or HYBRID)
            path: Optional root path to search
            extensions: Optional file extensions to filter
            case_sensitive: Case-sensitive search (content only)
            max_results: Maximum results to return
            include_context: Include context lines for content matches
            **kwargs: Additional mode-specific arguments

        Returns:
            List of search results with security validation:
            [
                {
                    'file': 'C:/path/to/file.txt',
                    'type': 'metadata' or 'content',
                    'line_number': 42,  # content matches only
                    'line': 'matching line',  # content matches only
                    'size': 1024,  # metadata matches only
                    'modified': timestamp,  # metadata matches only
                    'context_before': [...],  # if include_context=True
                    'context_after': [...]    # if include_context=True
                },
                ...
            ]
        """
        if mode == SearchMode.METADATA:
            return self._search_metadata(query, path, extensions, max_results, **kwargs)
        elif mode == SearchMode.CONTENT:
            return self._search_content(
                query, path, extensions, case_sensitive,
                max_results, include_context, **kwargs
            )
        elif mode == SearchMode.HYBRID:
            return self._search_hybrid(
                query, path, extensions, case_sensitive,
                max_results, include_context, **kwargs
            )
        else:
            raise ValueError(f"Unknown search mode: {mode}")

    def _search_metadata(
        self,
        query: str,
        path: str | None,
        extensions: list[str] | None,
        max_results: int,
        **kwargs
    ) -> list[dict]:
        """Search by file metadata (filename, path, size, date)."""
        # Get sort preference from kwargs
        sort_by = kwargs.get('sort_by', 'name')

        # Execute metadata search
        results = self.metadata_search.search(
            query=query,
            path=path,
            extensions=extensions,
            max_results=max_results * 2,  # Get extra for filtering
            sort_by=sort_by
        )

        # Filter by security
        filtered_results = []
        for result in results:
            file_path = result['path']

            # Check READ permission
            allowed, reason = self.security.is_allowed(file_path, Permission.READ)
            if allowed:
                result['type'] = 'metadata'
                filtered_results.append(result)
            else:
                logger.debug(f"Blocked metadata result: {file_path} - {reason}")

            # Limit results
            if len(filtered_results) >= max_results:
                break

        return filtered_results

    def _search_content(
        self,
        query: str,
        path: str | None,
        extensions: list[str] | None,
        case_sensitive: bool,
        max_results: int,
        include_context: bool,
        **kwargs
    ) -> list[dict]:
        """Search file contents."""
        # Get additional parameters
        whole_word = kwargs.get('whole_word', False)
        context_lines = 2 if include_context else 0

        # Execute content search
        results = self.content_search.search(
            pattern=query,
            path=path,
            extensions=extensions,
            case_sensitive=case_sensitive,
            whole_word=whole_word,
            max_results=max_results * 2,  # Get extra for filtering
            context_lines=context_lines
        )

        # Filter by security
        filtered_results = []
        for result in results:
            file_path = result['file']

            # Check READ permission
            allowed, reason = self.security.is_allowed(file_path, Permission.READ)
            if allowed:
                result['type'] = 'content'
                filtered_results.append(result)
            else:
                logger.debug(f"Blocked content result: {file_path} - {reason}")

            # Limit results
            if len(filtered_results) >= max_results:
                break

        return filtered_results

    def _search_hybrid(
        self,
        query: str,
        path: str | None,
        extensions: list[str] | None,
        case_sensitive: bool,
        max_results: int,
        include_context: bool,
        **kwargs
    ) -> list[dict]:
        """Hybrid search: combine metadata and content results."""
        # Split max_results between metadata and content
        metadata_limit = max_results // 2
        content_limit = max_results - metadata_limit

        # Execute both searches in parallel
        metadata_results = self._search_metadata(
            query, path, extensions, metadata_limit, **kwargs
        )

        content_results = self._search_content(
            query, path, extensions, case_sensitive,
            content_limit, include_context, **kwargs
        )

        # Merge results, prioritizing content matches
        all_results = []
        seen_files = set()

        # Add content matches first (higher relevance)
        for result in content_results:
            file_path = result['file']
            if file_path not in seen_files:
                all_results.append(result)
                seen_files.add(file_path)

        # Add metadata matches that aren't already in content results
        for result in metadata_results:
            file_path = result['path']
            if file_path not in seen_files:
                all_results.append(result)
                seen_files.add(file_path)

        return all_results[:max_results]

    def search_recent_files(
        self,
        days: int = 7,
        path: str | None = None,
        extensions: list[str] | None = None,
        max_results: int = 100
    ) -> list[dict]:
        """Search recently modified files with security filtering.

        Args:
            days: Number of days back to search
            path: Optional root path
            extensions: Optional file extensions
            max_results: Max results

        Returns:
            List of recent files (metadata format)
        """
        # Get recent files
        results = self.metadata_search.search_recent(
            path=path,
            days=days,
            extensions=extensions,
            max_results=max_results * 2  # Get extra for filtering
        )

        # Filter by security
        filtered_results = []
        for result in results:
            file_path = result['path']

            allowed, reason = self.security.is_allowed(file_path, Permission.READ)
            if allowed:
                result['type'] = 'metadata'
                filtered_results.append(result)

            if len(filtered_results) >= max_results:
                break

        return filtered_results

    def search_in_file(
        self,
        file_path: str,
        pattern: str,
        case_sensitive: bool = False,
        context_lines: int = 2
    ) -> tuple[bool, list[dict] | None]:
        """Search for pattern in a specific file with security check.

        Args:
            file_path: Path to file
            pattern: Search pattern
            case_sensitive: Case-sensitive search
            context_lines: Lines of context

        Returns:
            Tuple of (allowed, results):
            - allowed: Whether access was granted
            - results: List of matches if allowed, None otherwise
        """
        # Security check first
        allowed, reason = self.security.is_allowed(file_path, Permission.READ)
        if not allowed:
            logger.warning(f"Search denied for {file_path}: {reason}")
            return False, None

        # Execute search
        results = self.content_search.search_in_file(
            file_path=file_path,
            pattern=pattern,
            case_sensitive=case_sensitive,
            context_lines=context_lines
        )

        # Add type field
        for result in results:
            result['type'] = 'content'

        return True, results

    def search_by_extension(
        self,
        extension: str,
        path: str | None = None,
        max_results: int = 100
    ) -> list[dict]:
        """Find all files with specific extension (security filtered).

        Args:
            extension: File extension (e.g., '.py', '.txt')
            path: Optional root path
            max_results: Max results

        Returns:
            List of files with extension
        """
        results = self.metadata_search.search_by_extension(
            extension=extension,
            path=path,
            max_results=max_results * 2
        )

        # Filter by security
        filtered_results = []
        for result in results:
            allowed, _ = self.security.is_allowed(result['path'], Permission.READ)
            if allowed:
                result['type'] = 'metadata'
                filtered_results.append(result)

            if len(filtered_results) >= max_results:
                break

        return filtered_results

    def get_stats(self) -> dict:
        """Get search engine statistics.

        Returns:
            Dictionary with search engine info and security stats
        """
        return {
            'metadata_engine': 'Everything' if self.metadata_search.everything_available else 'Python Glob',
            'content_engine': 'Ripgrep' if self.content_search.ripgrep_available else 'Python Regex',
            'security': {
                'permission_level': self.security.permission_level.name,
                'stats': self.security.get_stats()
            }
        }


if __name__ == "__main__":
    # Test global search
    import logging
    logging.basicConfig(level=logging.INFO)

    print("\n" + "="*80)
    print("GLOBAL SEARCH TEST")
    print("="*80 + "\n")

    # Create search engine
    search = GlobalSearch(permission_level=PermissionLevel.NORMAL)

    # Print engine info
    stats = search.get_stats()
    print(f"Metadata Engine: {stats['metadata_engine']}")
    print(f"Content Engine: {stats['content_engine']}")
    print(f"Permission Level: {stats['security']['permission_level']}")
    print()

    # Test 1: Metadata search
    print("=" * 80)
    print("TEST 1: Metadata Search (filename='README')")
    print("=" * 80)

    results = search.search(
        query='README',
        mode=SearchMode.METADATA,
        path=str(Path.home() / "Proyectos" / "RAG"),
        max_results=5
    )

    print(f"Found {len(results)} files:\n")
    for i, result in enumerate(results, 1):
        print(f"{i}. {result['name']}")
        print(f"   Path: {result['path']}")
        print(f"   Size: {result['size']:,} bytes")
        print()

    # Test 2: Content search
    print("=" * 80)
    print("TEST 2: Content Search (pattern='SecurityManager')")
    print("=" * 80)

    results = search.search(
        query='SecurityManager',
        mode=SearchMode.CONTENT,
        path=str(Path.home() / "Proyectos" / "RAG"),
        extensions=['.py'],
        max_results=3,
        include_context=True
    )

    print(f"Found {len(results)} matches:\n")
    for i, result in enumerate(results, 1):
        print(f"{i}. {Path(result['file']).name}:{result['line_number']}")
        if 'context_before' in result and result['context_before']:
            for line in result['context_before']:
                print(f"   {line}")
        print(f" > {result['line']}")
        if 'context_after' in result and result['context_after']:
            for line in result['context_after']:
                print(f"   {line}")
        print()

    # Test 3: Hybrid search
    print("=" * 80)
    print("TEST 3: Hybrid Search (query='config')")
    print("=" * 80)

    results = search.search(
        query='config',
        mode=SearchMode.HYBRID,
        path=str(Path.home() / "Proyectos" / "RAG"),
        max_results=5
    )

    print(f"Found {len(results)} results:\n")
    for i, result in enumerate(results, 1):
        result_type = result['type']
        if result_type == 'content':
            print(f"{i}. [CONTENT] {Path(result['file']).name}:{result['line_number']}")
            print(f"   {result['line'][:80]}...")
        else:
            print(f"{i}. [METADATA] {result['name']}")
            print(f"   Path: {result['path']}")
        print()

    # Test 4: Recent files
    print("=" * 80)
    print("TEST 4: Recent Files (last 7 days)")
    print("=" * 80)

    results = search.search_recent_files(
        days=7,
        path=str(Path.home() / "Proyectos" / "RAG"),
        extensions=['.py', '.md'],
        max_results=5
    )

    print(f"Found {len(results)} recent files:\n")
    for i, result in enumerate(results, 1):
        from datetime import datetime
        mod_time = datetime.fromtimestamp(result['modified'])
        print(f"{i}. {result['name']}")
        print(f"   Modified: {mod_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print()

    # Print final stats
    print("=" * 80)
    print("SECURITY STATS")
    print("=" * 80)
    sec_stats = stats['security']['stats']
    print(f"Total operations: {sec_stats['total_operations']}")
    print(f"Allowed: {sec_stats['allowed']}")
    print(f"Denied: {sec_stats['denied']}")
