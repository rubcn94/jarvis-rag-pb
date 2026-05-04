"""Search tools for JARVIS - Integration with GlobalSearch."""
import logging
from pathlib import Path

from jarvis.search import GlobalSearch, SearchMode
from jarvis.security import Permission, SecurityManager
from jarvis.tools import BaseTool, ToolParameter, ToolResult
from jarvis.tools.tool_registry import ParameterType

logger = logging.getLogger(__name__)


class SearchFilesTool(BaseTool):
    """Search for files by name/metadata."""

    def __init__(self, security_manager: SecurityManager | None = None):
        """Initialize with optional security manager.

        Args:
            security_manager: SecurityManager instance for access control
        """
        self.global_search = GlobalSearch(security_manager=security_manager)

    @property
    def name(self) -> str:
        return "search_files"

    @property
    def description(self) -> str:
        return "Search for files by name, extension, or metadata"

    @property
    def category(self) -> str:
        return "search"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Search query (filename or pattern)",
                required=True
            ),
            ToolParameter(
                name="path",
                type=ParameterType.PATH,
                description="Directory to search in (default: current directory)",
                required=False,
                default=None
            ),
            ToolParameter(
                name="extensions",
                type=ParameterType.LIST,
                description="File extensions to filter (e.g., ['.txt', '.py'])",
                required=False,
                default=None
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Maximum number of results",
                required=False,
                default=100,
                validation=lambda x: x > 0
            ),
            ToolParameter(
                name="sort_by",
                type=ParameterType.STRING,
                description="Sort by: 'name', 'size', 'modified', or 'relevance'",
                required=False,
                default="relevance",
                validation=lambda x: x in ['name', 'size', 'modified', 'relevance']
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Search for files.

        Args:
            query: Search query
            path: Directory to search in
            extensions: File extensions filter
            max_results: Maximum results
            sort_by: Sort order

        Returns:
            ToolResult with search results
        """
        query = kwargs.get('query')
        path = kwargs.get('path')
        extensions = kwargs.get('extensions')
        max_results = kwargs.get('max_results', 100)
        sort_by = kwargs.get('sort_by', 'relevance')

        try:
            # Validate path if provided
            if path:
                search_path = Path(path)
                if not search_path.exists():
                    return self.format_error(f"Search path does not exist: {path}")
                if not search_path.is_dir():
                    return self.format_error(f"Search path is not a directory: {path}")

            # Perform metadata search
            results = self.global_search.search(
                query=query,
                mode=SearchMode.METADATA,
                path=path,
                extensions=extensions,
                max_results=max_results,
                sort_by=sort_by
            )

            # Format results
            formatted_results = []
            for result in results:
                formatted_results.append({
                    'path': result['path'],
                    'name': result['name'],
                    'size': result.get('size', 0),
                    'size_human': self._format_size(result.get('size', 0)),
                    'modified': result.get('modified', 'Unknown'),
                    'relevance_score': result.get('relevance_score', 0)
                })

            return self.format_success(
                data=formatted_results,
                metadata={
                    'query': query,
                    'search_path': path or 'current directory',
                    'total_results': len(formatted_results),
                    'sort_by': sort_by,
                    'extensions': extensions
                }
            )

        except Exception as e:
            logger.error(f"File search failed for query '{query}': {e}")
            return self.format_error(f"Search failed: {e}")

    def _format_size(self, size: int) -> str:
        """Format size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"


class SearchContentTool(BaseTool):
    """Search for text content within files."""

    def __init__(self, security_manager: SecurityManager | None = None):
        """Initialize with optional security manager.

        Args:
            security_manager: SecurityManager instance for access control
        """
        self.global_search = GlobalSearch(security_manager=security_manager)

    @property
    def name(self) -> str:
        return "search_content"

    @property
    def description(self) -> str:
        return "Search for text content within files"

    @property
    def category(self) -> str:
        return "search"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="pattern",
                type=ParameterType.STRING,
                description="Text pattern to search for (supports regex)",
                required=True
            ),
            ToolParameter(
                name="path",
                type=ParameterType.PATH,
                description="Directory or file to search in",
                required=False,
                default=None
            ),
            ToolParameter(
                name="extensions",
                type=ParameterType.LIST,
                description="File extensions to search (e.g., ['.txt', '.py'])",
                required=False,
                default=None
            ),
            ToolParameter(
                name="case_sensitive",
                type=ParameterType.BOOLEAN,
                description="Case-sensitive search",
                required=False,
                default=False
            ),
            ToolParameter(
                name="whole_word",
                type=ParameterType.BOOLEAN,
                description="Match whole words only",
                required=False,
                default=False
            ),
            ToolParameter(
                name="context_lines",
                type=ParameterType.INTEGER,
                description="Number of context lines to include",
                required=False,
                default=2,
                validation=lambda x: x >= 0
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Maximum number of results",
                required=False,
                default=100,
                validation=lambda x: x > 0
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Search file contents.

        Args:
            pattern: Search pattern
            path: Directory or file to search
            extensions: File extensions filter
            case_sensitive: Case-sensitive search
            whole_word: Match whole words only
            context_lines: Number of context lines
            max_results: Maximum results

        Returns:
            ToolResult with search results
        """
        pattern = kwargs.get('pattern')
        path = kwargs.get('path')
        extensions = kwargs.get('extensions')
        case_sensitive = kwargs.get('case_sensitive', False)
        whole_word = kwargs.get('whole_word', False)
        context_lines = kwargs.get('context_lines', 2)
        max_results = kwargs.get('max_results', 100)

        try:
            # Validate path if provided
            if path:
                search_path = Path(path)
                if not search_path.exists():
                    return self.format_error(f"Search path does not exist: {path}")

            # Perform content search
            results = self.global_search.search(
                query=pattern,
                mode=SearchMode.CONTENT,
                path=path,
                extensions=extensions,
                case_sensitive=case_sensitive,
                whole_word=whole_word,
                context_lines=context_lines,
                max_results=max_results
            )

            # Format results
            formatted_results = []
            for result in results:
                formatted_results.append({
                    'file': result['file'],
                    'line': result.get('line', 0),
                    'match': result.get('match', ''),
                    'context': result.get('context', []),
                    'relevance_score': result.get('relevance_score', 0)
                })

            return self.format_success(
                data=formatted_results,
                metadata={
                    'pattern': pattern,
                    'search_path': path or 'current directory',
                    'total_results': len(formatted_results),
                    'case_sensitive': case_sensitive,
                    'whole_word': whole_word,
                    'context_lines': context_lines,
                    'extensions': extensions
                }
            )

        except Exception as e:
            logger.error(f"Content search failed for pattern '{pattern}': {e}")
            return self.format_error(f"Search failed: {e}")


class HybridSearchTool(BaseTool):
    """Combined file and content search."""

    def __init__(self, security_manager: SecurityManager | None = None):
        """Initialize with optional security manager.

        Args:
            security_manager: SecurityManager instance for access control
        """
        self.global_search = GlobalSearch(security_manager=security_manager)

    @property
    def name(self) -> str:
        return "hybrid_search"

    @property
    def description(self) -> str:
        return "Search both filenames and file contents simultaneously"

    @property
    def category(self) -> str:
        return "search"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Search query for both filename and content",
                required=True
            ),
            ToolParameter(
                name="path",
                type=ParameterType.PATH,
                description="Directory to search in",
                required=False,
                default=None
            ),
            ToolParameter(
                name="extensions",
                type=ParameterType.LIST,
                description="File extensions to search",
                required=False,
                default=None
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Maximum number of results",
                required=False,
                default=50,
                validation=lambda x: x > 0
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Perform hybrid search.

        Args:
            query: Search query
            path: Directory to search
            extensions: File extensions filter
            max_results: Maximum results

        Returns:
            ToolResult with combined search results
        """
        query = kwargs.get('query')
        path = kwargs.get('path')
        extensions = kwargs.get('extensions')
        max_results = kwargs.get('max_results', 50)

        try:
            # Validate path if provided
            if path:
                search_path = Path(path)
                if not search_path.exists():
                    return self.format_error(f"Search path does not exist: {path}")

            # Perform hybrid search
            results = self.global_search.search(
                query=query,
                mode=SearchMode.HYBRID,
                path=path,
                extensions=extensions,
                max_results=max_results
            )

            # Separate results by type
            file_matches = [r for r in results if r.get('type') == 'metadata']
            content_matches = [r for r in results if r.get('type') == 'content']

            return self.format_success(
                data={
                    'file_matches': file_matches,
                    'content_matches': content_matches,
                    'all_results': results
                },
                metadata={
                    'query': query,
                    'search_path': path or 'current directory',
                    'total_results': len(results),
                    'file_matches_count': len(file_matches),
                    'content_matches_count': len(content_matches),
                    'extensions': extensions
                }
            )

        except Exception as e:
            logger.error(f"Hybrid search failed for query '{query}': {e}")
            return self.format_error(f"Search failed: {e}")
