"""Content-based file search using Ripgrep or native fallback."""
import logging
import re
import shutil
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


class ContentSearch:
    """Search file contents using ripgrep or native fallback.

    Uses ripgrep (rg) if available, otherwise falls back to
    native Python line-by-line search.
    """

    def __init__(self):
        """Initialize content search engine."""
        self.ripgrep_available = self._check_ripgrep()

        if self.ripgrep_available:
            logger.info("Using ripgrep for content search")
        else:
            logger.info("Using native Python fallback for content search")

    def _check_ripgrep(self) -> bool:
        """Check if ripgrep (rg) is available."""
        return shutil.which("rg") is not None or shutil.which("rg.exe") is not None

    def search(
        self,
        pattern: str,
        path: str | None = None,
        extensions: list[str] | None = None,
        case_sensitive: bool = False,
        whole_word: bool = False,
        max_results: int = 100,
        context_lines: int = 0
    ) -> list[dict]:
        """Search file contents for pattern.

        Args:
            pattern: Search pattern (regex supported)
            path: Optional root path to search
            extensions: Optional list of extensions to include
            case_sensitive: Whether search is case-sensitive
            whole_word: Match whole words only
            max_results: Maximum number of matches
            context_lines: Number of context lines to include

        Returns:
            List of search results:
            [
                {
                    'file': 'C:/path/to/file.txt',
                    'line_number': 42,
                    'line': 'matching line content',
                    'context_before': ['line 41'],  # if context_lines > 0
                    'context_after': ['line 43']    # if context_lines > 0
                },
                ...
            ]
        """
        if self.ripgrep_available:
            return self._search_ripgrep(
                pattern, path, extensions, case_sensitive,
                whole_word, max_results, context_lines
            )
        else:
            return self._search_native(
                pattern, path, extensions, case_sensitive,
                whole_word, max_results, context_lines
            )

    def _search_ripgrep(
        self,
        pattern: str,
        path: str | None,
        extensions: list[str] | None,
        case_sensitive: bool,
        whole_word: bool,
        max_results: int,
        context_lines: int
    ) -> list[dict]:
        """Search using ripgrep."""
        cmd = ['rg']

        # Add flags
        cmd.extend([
            '--line-number',    # Show line numbers
            '--no-heading',     # Don't group by file
            '--with-filename',  # Always show filename
        ])

        # Case sensitivity
        if not case_sensitive:
            cmd.append('--ignore-case')

        # Whole word matching
        if whole_word:
            cmd.append('--word-regexp')

        # Context lines
        if context_lines > 0:
            cmd.extend(['-C', str(context_lines)])

        # Max results
        cmd.extend(['--max-count', str(max_results)])

        # Extension filter
        if extensions:
            for ext in extensions:
                cmd.extend(['-t', ext.lstrip('.')])

        # Pattern
        cmd.append(pattern)

        # Path
        if path:
            cmd.append(path)

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )

            # ripgrep returns 1 if no matches found (not an error)
            if result.returncode > 1:
                logger.error(f"Ripgrep error: {result.stderr}")
                return []

            # Parse results — rg with -C uses file:line:content for matches
            # and file:line-context_line for context (dash separator).
            matches = []
            # Track pending context lines for the current match
            pending: dict | None = None
            after_buf: list[str] = []

            def flush_pending() -> None:
                if pending is not None:
                    if after_buf:
                        pending['context_after'] = list(after_buf)
                    matches.append(pending)

            for raw_line in result.stdout.split('\n'):
                if not raw_line or raw_line == '--':
                    if raw_line == '--':
                        flush_pending()
                        pending = None
                        after_buf = []
                    continue

                # Match line: file:line_number:content
                colon_pos1 = raw_line.find(':')
                if colon_pos1 < 0:
                    continue
                colon_pos2 = raw_line.find(':', colon_pos1 + 1)

                # Context line uses '-' as separator: file:line_number-content
                dash_pos = raw_line.find('-', colon_pos1 + 1)

                is_match = colon_pos2 > 0 and (dash_pos < 0 or colon_pos2 < dash_pos)

                if is_match:
                    try:
                        file_part = raw_line[:colon_pos1]
                        line_num = int(raw_line[colon_pos1 + 1:colon_pos2])
                        content = raw_line[colon_pos2 + 1:]
                    except (ValueError, IndexError):
                        continue
                    flush_pending()
                    after_buf = []
                    pending = {
                        'file': file_part,
                        'line_number': line_num,
                        'line': content,
                    }
                    if context_lines > 0:
                        pending['context_before'] = []
                        pending['context_after'] = []
                elif pending is not None and context_lines > 0:
                    # Context line
                    try:
                        sep = raw_line.find('-', colon_pos1 + 1)
                        content = raw_line[sep + 1:] if sep > 0 else raw_line
                    except IndexError:
                        content = raw_line
                    after_buf.append(content)

            flush_pending()
            return matches[:max_results]

        except subprocess.TimeoutExpired:
            logger.error("Ripgrep search timed out")
            return []
        except Exception as e:
            logger.error(f"Ripgrep search error: {e}")
            return []

    def _search_native(
        self,
        pattern: str,
        path: str | None,
        extensions: list[str] | None,
        case_sensitive: bool,
        whole_word: bool,
        max_results: int,
        context_lines: int
    ) -> list[dict]:
        """Search using native Python."""
        root_path = Path(path) if path else Path.home()

        if not root_path.exists():
            logger.warning(f"Search path does not exist: {root_path}")
            return []

        # Compile regex pattern
        flags = 0 if case_sensitive else re.IGNORECASE
        if whole_word:
            pattern = r'\b' + pattern + r'\b'

        try:
            regex = re.compile(pattern, flags)
        except re.error as e:
            logger.error(f"Invalid regex pattern: {e}")
            return []

        matches = []

        try:
            # Search files recursively
            for file_path in root_path.rglob('*'):
                # Skip directories
                if not file_path.is_file():
                    continue

                # Filter by extension
                if extensions and file_path.suffix not in extensions:
                    continue

                # Try to read file as text
                try:
                    with open(file_path, encoding='utf-8', errors='ignore') as f:
                        lines = f.readlines()

                    # Search each line
                    for line_num, line in enumerate(lines, 1):
                        if regex.search(line):
                            match = {
                                'file': str(file_path),
                                'line_number': line_num,
                                'line': line.rstrip('\n')
                            }

                            # Add context if requested
                            if context_lines > 0:
                                start = max(0, line_num - context_lines - 1)
                                end = min(len(lines), line_num + context_lines)

                                match['context_before'] = [
                                    lines[i].rstrip('\n')
                                    for i in range(start, line_num - 1)
                                ]
                                match['context_after'] = [
                                    lines[i].rstrip('\n')
                                    for i in range(line_num, end)
                                ]

                            matches.append(match)

                            # Limit results
                            if len(matches) >= max_results:
                                return matches

                except (OSError, PermissionError, UnicodeDecodeError):
                    # Skip files we can't read
                    continue

        except Exception as e:
            logger.error(f"Native content search error: {e}")
            return []

        return matches

    def search_in_file(
        self,
        file_path: str,
        pattern: str,
        case_sensitive: bool = False,
        context_lines: int = 2
    ) -> list[dict]:
        """Search for pattern in a specific file.

        Args:
            file_path: Path to file
            pattern: Search pattern
            case_sensitive: Case-sensitive search
            context_lines: Lines of context to include

        Returns:
            List of matches in the file
        """
        file = Path(file_path)
        if not file.exists() or not file.is_file():
            return []

        # Use native search for single file
        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            regex = re.compile(pattern, flags)
        except re.error:
            return []

        matches = []

        try:
            with open(file, encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            for line_num, line in enumerate(lines, 1):
                if regex.search(line):
                    match = {
                        'file': str(file),
                        'line_number': line_num,
                        'line': line.rstrip('\n')
                    }

                    if context_lines > 0:
                        start = max(0, line_num - context_lines - 1)
                        end = min(len(lines), line_num + context_lines)

                        match['context_before'] = [
                            lines[i].rstrip('\n')
                            for i in range(start, line_num - 1)
                        ]
                        match['context_after'] = [
                            lines[i].rstrip('\n')
                            for i in range(line_num, end)
                        ]

                    matches.append(match)

        except (OSError, PermissionError, UnicodeDecodeError):
            pass

        return matches


if __name__ == "__main__":
    # Test content search
    logging.basicConfig(level=logging.INFO)

    searcher = ContentSearch()

    print("\n" + "="*80)
    print("CONTENT SEARCH TEST")
    print("="*80 + "\n")

    # Test 1: Search for a pattern in Python files
    print("Searching for 'import' in Python files...")
    results = searcher.search(
        pattern='import',
        path=str(Path.home() / "Proyectos" / "RAG"),
        extensions=['.py'],
        max_results=3
    )

    for i, match in enumerate(results, 1):
        print(f"{i}. {Path(match['file']).name}:{match['line_number']}")
        print(f"   {match['line']}")
        print()

    # Test 2: Search with context
    print("\nSearching for 'SecurityManager' with context...")
    results = searcher.search(
        pattern='SecurityManager',
        path=str(Path.home() / "Proyectos" / "RAG"),
        extensions=['.py'],
        max_results=2,
        context_lines=1
    )

    for i, match in enumerate(results, 1):
        print(f"{i}. {Path(match['file']).name}:{match['line_number']}")
        if 'context_before' in match:
            for line in match['context_before']:
                print(f"   {line}")
        print(f" > {match['line']}")
        if 'context_after' in match:
            for line in match['context_after']:
                print(f"   {line}")
        print()
