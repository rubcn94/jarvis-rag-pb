"""Smart Launcher - Intelligent resource resolution for JARVIS."""

import logging
import os
import subprocess
import sys
from pathlib import Path

if sys.platform == "win32":
    pass  # type: ignore[import]

from ...discovery.app_registry import ApplicationRegistry
from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class SmartLauncherTool(BaseTool):
    """Intelligent launcher that auto-detects and opens any resource.

    Handles:
    - Native apps (Claude Desktop, Netflix app, Spotify, etc.)
    - Web services (YouTube, Gmail, etc.)
    - Files by name (PDFs, documents)
    - Browsers with specific sites

    Priority order:
    1. Check if it's a native installed app (auto-discovered)
    2. Check if it's a known website/service
    3. Search for files matching the name
    4. Fall back to web search
    """

    def __init__(self):
        """Initialize SmartLauncher with auto-discovery."""
        super().__init__()
        # Initialize ApplicationRegistry for auto-discovery
        self.app_registry = ApplicationRegistry()
        # Discover apps on first use (uses cache if available)
        self.app_registry.discover_applications()
        logger.info(f"SmartLauncher initialized with {len(self.app_registry.apps)} discovered apps")

        # Initialize FindDirectoryTool for directory lookups
        from .directory_search_tool import FindDirectoryTool
        self.find_directory = FindDirectoryTool()

    # Explicit app aliases (for disambiguation)
    # These map short names to specific native apps
    APP_ALIASES = {
        'proton': 'ProtonDrive',
        'protondrive': 'ProtonDrive',
        'claude-code': 'Claude Code',
        'claude code': 'Claude Code',
        'claudecode': 'Claude Code',
    }

    # Known web services/sites (fallback if no native app found)
    # PRIORITY: These take precedence over partial app name matches
    WEB_SERVICES = {
        'netflix': 'https://www.netflix.com',
        'youtube': 'https://www.youtube.com',
        'gmail': 'https://mail.google.com',
        'github': 'https://github.com',
        'twitter': 'https://twitter.com',
        'x': 'https://x.com',
        'facebook': 'https://www.facebook.com',
        'instagram': 'https://www.instagram.com',
        'linkedin': 'https://www.linkedin.com',
        'reddit': 'https://www.reddit.com',
        'twitch': 'https://www.twitch.tv',
        'spotify web': 'https://open.spotify.com',
        'chatgpt': 'https://chat.openai.com',
        'claude ai': 'https://claude.ai',  # Changed from 'claude' to 'claude ai' to avoid conflict with Claude Code CLI
        'google': 'https://www.google.com',
        'maps': 'https://maps.google.com',
        'drive': 'https://drive.google.com',  # PRIORITY: "drive" → Google Drive
        'google drive': 'https://drive.google.com',
        'docs': 'https://docs.google.com',
        'whatsapp': 'https://web.whatsapp.com',
        'telegram': 'https://web.telegram.org',
    }

    # Default browser paths
    BROWSERS = {
        'brave': [
            r'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe',
            r'C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe',
        ],
        'chrome': [
            r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
        ],
        'firefox': [
            r'C:\Program Files\Mozilla Firefox\firefox.exe',
        ],
        'edge': [
            r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        ],
    }

    # File search directories (common document locations)
    SEARCH_DIRS = [
        Path.home() / 'Documents',
        Path.home() / 'Desktop',
        Path.home() / 'Downloads',
        Path('C:/Users') / os.getenv('USERNAME', '') / 'Proyectos',
        Path('D:/Users') / os.getenv('USERNAME', '') / 'Desktop',
        Path('D:/Recursos'),
    ]

    @property
    def name(self) -> str:
        return "smart_launch"

    @property
    def description(self) -> str:
        return "Abre automáticamente cualquier app, sitio web o archivo. Ejemplos: 'claude', 'netflix', 'youtube', 'pdf título X'"

    def parameters(self) -> list:
        return [
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Lo que quieres abrir (app, web, archivo). Ej: 'netflix', 'claude', 'youtube', 'security+ pdf'",
                required=True
            ),
            ToolParameter(
                name="browser",
                type=ParameterType.STRING,
                description="Navegador preferido para webs (brave, chrome, firefox). Default: brave",
                required=False
            ),
            ToolParameter(
                name="choice",
                type=ParameterType.INTEGER,
                description="User's choice index (1-based) when multiple options are presented",
                required=False
            ),
            ToolParameter(
                name="search_query",
                type=ParameterType.STRING,
                description="Search query to perform on the service (e.g., 'aitana' on YouTube)",
                required=False
            ),
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE

    @property
    def category(self) -> str:
        return "system"

    def _resolve_lnk(self, lnk_path: str) -> str | None:
        """Resolve .lnk shortcut target via PowerShell (no pywin32 needed)."""
        if sys.platform != 'win32':
            return None
        try:
            result = subprocess.run(
                ['powershell', '-Command',
                 f'$sh = New-Object -COM WScript.Shell; $sh.CreateShortcut("{lnk_path}").TargetPath'],
                capture_output=True, text=True, timeout=5
            )
            target = result.stdout.strip()
            if target and Path(target).exists():
                return target
        except Exception:
            pass
        return None

    def _get_store_app_id(self, app_name: str) -> str | None:
        """Get Windows Store AppUserModelID for launching via shell:AppsFolder."""
        if sys.platform != 'win32':
            return None
        try:
            result = subprocess.run(
                ['powershell', '-Command',
                 f'Get-AppxPackage *{app_name}* | ForEach-Object {{ '
                 f'(Get-AppxPackageManifest $_).Package.Applications.Application | '
                 f'ForEach-Object {{ $_.Id }} | Select-Object -First 1 }}; '
                 f'$pkg = Get-AppxPackage *{app_name}* | Select-Object -First 1; '
                 f'if ($pkg) {{ $pkg.PackageFamilyName }}'],
                capture_output=True, text=True, timeout=8
            )
            lines = [l.strip() for l in result.stdout.strip().split('\n') if l.strip()]
            if lines:
                family_name = lines[-1]
                result2 = subprocess.run(
                    ['powershell', '-Command',
                     f'(Get-AppxPackageManifest (Get-AppxPackage *{app_name}* | Select-Object -First 1))'
                     f'.Package.Applications.Application[0].Id'],
                    capture_output=True, text=True, timeout=5
                )
                app_id = result2.stdout.strip()
                if family_name and app_id:
                    return f'{family_name}!{app_id}'
                elif family_name:
                    return f'{family_name}!App'
        except Exception:
            pass
        return None

    def _detect_resource_type(self, query: str, persistent_memory=None) -> tuple[str, str | None, list | None]:
        """Detect what type of resource the user wants to open.

        Returns:
            Tuple of (resource_type, resolved_value, all_matches)
            resource_type: 'native_app', 'web_service', 'directory', 'file', 'unknown', 'multiple'
            resolved_value: Path/URL/Command to execute (or None if multiple)
            all_matches: List of all matches if multiple found
        """
        query_lower = query.lower().strip()

        # Check if user has a saved preference for this query
        if persistent_memory:
            saved_pref = persistent_memory.get_app_preference(query_lower)
            if saved_pref and saved_pref.get('count', 0) >= 2:
                # User has chosen this at least twice, use it
                logger.info(f"Using saved preference for '{query_lower}': {saved_pref['path']} (count: {saved_pref['count']})")
                return (saved_pref['type'], saved_pref['path'], None)

        # PRIORITY CHECK 1: If query matches an explicit app alias, use it directly
        if query_lower in self.APP_ALIASES:
            alias_target = self.APP_ALIASES[query_lower]
            logger.info(f"Matched explicit app alias: '{query_lower}' -> '{alias_target}'")
            app_paths = self.app_registry.find_app(alias_target)
            if app_paths and len(app_paths) > 0:
                # Return first valid path
                for app_path in app_paths:
                    if Path(app_path).exists():
                        return ('native_app', app_path, None)

        # PRIORITY CHECK 2: If query is an exact match for a high-priority web service, use it directly
        # This prevents "drive" from opening ProtonDrive instead of Google Drive
        # YouTube included: always open in browser (PWAs don't handle search/navigation well)
        HIGH_PRIORITY_WEB_SERVICES = ['drive', 'google drive', 'gmail', 'youtube', 'github']
        if query_lower in HIGH_PRIORITY_WEB_SERVICES and query_lower in self.WEB_SERVICES:
            logger.info(f"Exact match for high-priority web service: {query_lower}")
            return ('web_service', self.WEB_SERVICES[query_lower], None)

        # 1. Check for native apps first (using auto-discovered registry)
        # PRIORITY: Native apps override web services (e.g., "navegador" should open browser, not go to YouTube)
        # Collect ALL valid matches first
        all_app_matches = []
        app_paths = self.app_registry.find_app(query_lower)

        if app_paths:
            lnk_paths = []
            store_found = False

            for app_path in app_paths:
                if app_path.endswith('.lnk'):
                    lnk_paths.append(app_path)
                    continue

                if app_path == 'windows_store_app':
                    store_found = True
                    continue

                # Valid executable path
                path_obj = Path(app_path)
                if path_obj.exists() and path_obj.is_file():
                    all_app_matches.append({
                        'type': 'native_app',
                        'path': app_path,
                        'name': path_obj.stem,
                        'display': f"App: {path_obj.stem}"
                    })

            # Try resolving .lnk shortcuts
            for lnk_path in lnk_paths:
                resolved = self._resolve_lnk(lnk_path)
                if resolved:
                    all_app_matches.append({
                        'type': 'native_app',
                        'path': resolved,
                        'name': Path(resolved).stem,
                        'display': f"App: {Path(resolved).stem} (shortcut)"
                    })
                elif Path(lnk_path).exists():
                    all_app_matches.append({
                        'type': 'native_app',
                        'path': lnk_path,
                        'name': Path(lnk_path).stem,
                        'display': f"App: {Path(lnk_path).stem} (shortcut)"
                    })

            # Try Windows Store app
            if store_found:
                app_id = self._get_store_app_id(query_lower)
                if app_id:
                    all_app_matches.append({
                        'type': 'native_app',
                        'path': f'explorer.exe shell:AppsFolder\\{app_id}',
                        'name': query_lower,
                        'display': f"App: {query_lower} (Microsoft Store)"
                    })
                elif self._check_windows_store_app(query_lower):
                    all_app_matches.append({
                        'type': 'native_app',
                        'path': f'explorer.exe shell:AppsFolder\\{query_lower}',
                        'name': query_lower,
                        'display': f"App: {query_lower} (Microsoft Store)"
                    })

            # If single match, return it directly
            if len(all_app_matches) == 1:
                match = all_app_matches[0]
                logger.info(f"Found single native app: {match['path']}")
                return ('native_app', match['path'], None)

        # 2. Check for directories (using FindDirectoryTool with PathIndexer cache)
        # PRIORITY: Directories override web services (e.g., "proyectos" should open dir, not web)
        all_dir_matches = []
        try:
            dir_result = self.find_directory.execute(directory_name=query_lower, max_results=5, search_depth=2)
            if dir_result.success and dir_result.data and dir_result.data.get('matches'):
                for directory_path in dir_result.data['matches']:
                    all_dir_matches.append({
                        'type': 'directory',
                        'path': directory_path,
                        'name': Path(directory_path).name,
                        'display': f"Carpeta: {directory_path}"
                    })
        except Exception as e:
            logger.debug(f"Directory search failed for '{query_lower}': {e}")

        # 3. Check for web services (ONLY if no native app or directory found)
        # IMPORTANT: This now runs AFTER native app AND directory checks
        all_web_matches = []
        for service_name, url in self.WEB_SERVICES.items():
            if service_name in query_lower or query_lower in service_name:
                # Double-check: don't match if query is an exact alias for a native app
                if query_lower in ['navegador', 'browser', 'chrome', 'firefox', 'brave', 'edge']:
                    logger.debug(f"Skipping web service match for '{query_lower}' (reserved for native browser)")
                    continue
                all_web_matches.append({
                    'type': 'web_service',
                    'path': url,
                    'name': service_name,
                    'display': f"Web: {service_name}"
                })
                break  # Only one web service match

        # Consolidate all matches
        all_matches = all_app_matches + all_dir_matches + all_web_matches

        # If multiple matches, return them for user selection
        if len(all_matches) > 1:
            logger.info(f"Found {len(all_matches)} matches for '{query_lower}'")
            return ('multiple', None, all_matches)

        # If single match from any source, return it
        if len(all_matches) == 1:
            match = all_matches[0]
            logger.info(f"Found single match: {match['type']} -> {match['path']}")
            return (match['type'], match['path'], None)

        # 4. Check if it looks like a file search query
        file_extensions = ['.pdf', '.docx', '.xlsx', '.txt', '.pptx', 'documento', 'pdf', 'doc']
        if any(ext in query_lower for ext in file_extensions):
            # Extract search terms (remove common words)
            search_terms = query_lower
            for noise in ['abreme', 'abre', 'el', 'la', 'pdf', 'documento', 'archivo']:
                search_terms = search_terms.replace(noise, '')
            search_terms = search_terms.strip()

            if search_terms:
                found_file = self._search_file(search_terms)
                if found_file:
                    return ('file', found_file, None)

        # 5. Try fuzzy matching with known apps before giving up
        from difflib import get_close_matches

        # Get all known app names from registry
        all_known_apps = []
        try:
            # Get registered app names
            for app_name in self.app_registry.name_to_path.keys():
                all_known_apps.append(app_name.lower())
        except Exception:
            pass

        # Add aliases
        all_known_apps.extend(self.APP_ALIASES.keys())

        # Try fuzzy match
        fuzzy_matches = get_close_matches(query_lower, all_known_apps, n=3, cutoff=0.7)
        if fuzzy_matches:
            logger.info(f"Fuzzy match for '{query_lower}': {fuzzy_matches}")
            # Try to open the best match
            best_match = fuzzy_matches[0]

            # Check if it's an alias
            if best_match in self.APP_ALIASES:
                alias_target = self.APP_ALIASES[best_match]
                app_paths = self.app_registry.find_app(alias_target)
                if app_paths:
                    for app_path in app_paths:
                        if Path(app_path).exists():
                            logger.info(f"Opening fuzzy-matched app: {best_match} -> {app_path}")
                            return ('native_app', app_path, None)

            # Otherwise try direct registry lookup
            app_paths = self.app_registry.find_app(best_match)
            if app_paths:
                for app_path in app_paths:
                    if app_path.endswith('.lnk'):
                        resolved = self._resolve_lnk(app_path)
                        if resolved:
                            logger.info(f"Opening fuzzy-matched app: {best_match} -> {resolved}")
                            return ('native_app', resolved, None)
                    elif Path(app_path).exists():
                        logger.info(f"Opening fuzzy-matched app: {best_match} -> {app_path}")
                        return ('native_app', app_path, None)

        # 6. Unknown - might be a direct URL
        if query.startswith('http://') or query.startswith('https://'):
            return ('web_service', query, None)

        return ('unknown', None, None)

    def _check_windows_store_app(self, app_id: str) -> bool:
        """Check if a Windows Store app is installed."""
        if sys.platform != 'win32':
            return False

        try:
            # Try to list installed packages (requires PowerShell)
            result = subprocess.run(
                ['powershell', '-Command', f'Get-AppxPackage *{app_id}*'],
                capture_output=True,
                text=True,
                timeout=3
            )
            return bool(result.stdout.strip())
        except:
            return False

    def _search_file(self, query: str) -> str | None:
        """Search for files matching query in common directories.

        Args:
            query: Search terms

        Returns:
            Full path to file if found, None otherwise
        """
        query_lower = query.lower()

        for search_dir in self.SEARCH_DIRS:
            if not search_dir.exists():
                continue

            try:
                # Search recursively with depth limit
                for file_path in search_dir.rglob('*'):
                    if file_path.is_file():
                        filename_lower = file_path.name.lower()

                        # Check if all query terms are in filename
                        if all(term in filename_lower for term in query_lower.split()):
                            logger.info(f"Found matching file: {file_path}")
                            return str(file_path)
            except (PermissionError, OSError) as e:
                logger.debug(f"Cannot search in {search_dir}: {e}")
                continue

        return None

    def _get_browser_path(self, browser_name: str = 'brave') -> str | None:
        """Get path to preferred browser."""
        browser_lower = browser_name.lower()

        if browser_lower in self.BROWSERS:
            for path in self.BROWSERS[browser_lower]:
                if Path(path).exists():
                    return path

        # Default to system default browser
        return None

    def _launch_native_app(self, app_path: str) -> ToolResult:
        """Launch a native application."""
        try:
            logger.info(f"Launching native app: {app_path}")

            if sys.platform == 'win32':
                if 'shell:AppsFolder' in app_path:
                    # Windows Store app via shell:AppsFolder — use explorer.exe
                    cmd_parts = app_path.split()
                    subprocess.Popen(
                        cmd_parts,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                    )
                elif app_path.lower().endswith('.lnk'):
                    # .lnk shortcut — launch via os.startfile (Windows handles resolution)
                    os.startfile(app_path)
                else:
                    # Regular executable
                    subprocess.Popen(
                        app_path,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                    )
            else:
                subprocess.Popen(
                    [app_path],
                    start_new_session=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

            return ToolResult(
                success=True,
                data={"type": "native_app", "path": app_path}
            )
        except Exception as e:
            logger.error(f"Failed to launch app: {e}")
            return ToolResult(success=False, error=str(e))

    def _launch_web_service(self, url: str, browser: str = 'brave') -> ToolResult:
        """Launch web service in browser."""
        try:
            logger.debug(f"_launch_web_service: Called with url={url}, browser={browser}")
            browser_path = self._get_browser_path(browser)
            logger.debug(f"_launch_web_service: browser_path={browser_path}")

            if browser_path:
                # Launch in specific browser
                logger.info(f"Opening {url} in {browser}")
                logger.debug(f"_launch_web_service: Executing: [{browser_path}, {url}]")
                subprocess.Popen(
                    [browser_path, url],
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS if sys.platform == 'win32' else 0,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                logger.debug("_launch_web_service: subprocess.Popen completed")
            else:
                # Fallback to system default
                logger.info(f"Opening {url} in default browser")
                logger.debug(f"_launch_web_service: Using os.startfile({url})")
                if sys.platform == 'win32':
                    os.startfile(url)
                else:
                    subprocess.Popen(['xdg-open', url])
                logger.debug("_launch_web_service: os.startfile completed")

            logger.debug("_launch_web_service: Returning success=True")
            return ToolResult(
                success=True,
                data={"type": "web_service", "url": url, "browser": browser}
            )
        except Exception as e:
            logger.error(f"Failed to open web service: {e}")
            logger.debug(f"_launch_web_service: EXCEPTION: {e}")
            return ToolResult(success=False, error=str(e))

    def _launch_directory(self, directory_path: str) -> ToolResult:
        """Open directory in file explorer."""
        try:
            logger.info(f"Opening directory: {directory_path}")

            if sys.platform == 'win32':
                # Windows: use explorer.exe
                subprocess.Popen(['explorer', directory_path])
            elif sys.platform == 'darwin':
                # macOS: use open command
                subprocess.Popen(['open', directory_path])
            else:
                # Linux: use xdg-open
                subprocess.Popen(['xdg-open', directory_path])

            return ToolResult(
                success=True,
                data={"type": "directory", "path": directory_path}
            )
        except Exception as e:
            logger.error(f"Failed to open directory: {e}")
            return ToolResult(success=False, error=str(e))

    def _launch_file(self, file_path: str) -> ToolResult:
        """Open file with default application."""
        try:
            logger.info(f"Opening file: {file_path}")

            if sys.platform == 'win32':
                os.startfile(file_path)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', file_path])
            else:
                subprocess.Popen(['xdg-open', file_path])

            return ToolResult(
                success=True,
                data={"type": "file", "path": file_path}
            )
        except Exception as e:
            logger.error(f"Failed to open file: {e}")
            return ToolResult(success=False, error=str(e))

    def execute(self, query: str, browser: str = 'brave', persistent_memory=None, choice: int = None, search_query: str = None) -> ToolResult:
        """Execute smart launch.

        Args:
            query: What to open
            browser: Preferred browser for web services
            persistent_memory: PersistentMemory instance for saving preferences
            choice: User's choice index (1-based) if multiple options were presented

        Returns:
            ToolResult with launch status
        """
        logger.debug(f"SmartLauncher.execute: query={query}, browser={browser}, choice={choice}, search_query={search_query}")
        logger.info(f"SmartLauncher received query: {query}, choice: {choice}, search_query: {search_query}")

        # If search_query is provided, open directly in browser with search
        # PWAs don't handle search parameters well, so we skip native app and go straight to browser
        if search_query:
            import urllib.parse
            encoded_query = urllib.parse.quote(search_query)

            # Map query to search URL
            service_lower = query.lower().strip()
            search_url = None

            # YouTube search
            if 'youtube' in service_lower or 'yt' in service_lower:
                search_url = f"https://www.youtube.com/results?search_query={encoded_query}"
                logger.info(f"YouTube search: '{search_query}' -> {search_url}")
            # Google search (default)
            elif 'google' in service_lower or not search_url:
                search_url = f"https://www.google.com/search?q={encoded_query}"
                logger.info(f"Google search: '{search_query}' -> {search_url}")

            if search_url:
                return self._launch_web_service(search_url, browser)

        # Clean query - remove common noise words
        cleaned_query = query.lower().strip()

        # Detect if this is an explicit OPEN request (abre, open, etc.)
        open_keywords = ['abre', 'abrir', 'open', 'lanza', 'launch']
        has_open_keyword = any(kw in cleaned_query.split() for kw in open_keywords)

        # Detect if this is an explicit search request
        search_keywords = ['busca', 'buscar', 'search', 'encuentra', 'google']
        is_search_request = any(cleaned_query.startswith(kw) for kw in search_keywords)

        # If explicit search, extract search terms
        if is_search_request:
            for kw in search_keywords:
                if cleaned_query.startswith(kw):
                    search_query = cleaned_query[len(kw):].strip()
                    if search_query:
                        logger.info(f"Detected search request: '{search_query}'")
                        import urllib.parse
                        encoded_query = urllib.parse.quote(search_query)
                        google_url = f"https://www.google.com/search?q={encoded_query}"
                        return self._launch_web_service(google_url, browser)

        noise_words = ['abre', 'abrir', 'open', 'muestra', 'mostrar', 'lanza', 'launch', 'el', 'la', 'los', 'las']

        # Only remove noise if query has multiple words
        if len(cleaned_query.split()) > 1:
            import re
            for noise in noise_words:
                # Remove whole words only (with word boundaries)
                cleaned_query = re.sub(r'\b' + noise + r'\b', '', cleaned_query)
            cleaned_query = cleaned_query.strip()

        # Use cleaned query if it's not empty, otherwise use original
        final_query = cleaned_query if cleaned_query else query
        logger.info(f"Cleaned query: '{query}' -> '{final_query}' (has_open_keyword: {has_open_keyword})")

        # Validate query BEFORE trying to open anything
        # This prevents opening nonsensical things like "jamboree youtube y mujer gitana"
        is_valid = self._validate_query(final_query)
        if not is_valid:
            logger.warning(f"Query '{final_query}' failed validation")
            return ToolResult(
                success=False,
                error=f"No entendí qué quieres abrir: '{final_query}'",
                data={
                    "invalid_query": True,
                    "query": final_query,
                    "suggestion": "Intenta reformular tu solicitud de forma más clara"
                }
            )

        # Detect resource type
        resource_type, resolved_value, all_matches = self._detect_resource_type(final_query, persistent_memory)

        logger.info(f"Detected: {resource_type} -> {resolved_value}")

        # Handle multiple matches
        if resource_type == 'multiple' and all_matches:
            # If user already made a choice
            if choice is not None and 1 <= choice <= len(all_matches):
                chosen_match = all_matches[choice - 1]
                logger.debug(f"SmartLauncher: User chose option {choice}: type={chosen_match['type']}, path={chosen_match['path']}")
                logger.info(f"User chose option {choice}: {chosen_match['path']}")

                # Save preference
                if persistent_memory:
                    persistent_memory.save_app_preference(final_query, chosen_match['path'], chosen_match['type'])

                # Launch the chosen resource
                if chosen_match['type'] == 'native_app':
                    logger.debug(f"SmartLauncher: Launching native_app: {chosen_match['path']}")
                    return self._launch_native_app(chosen_match['path'])
                elif chosen_match['type'] == 'directory':
                    logger.debug(f"SmartLauncher: Launching directory: {chosen_match['path']}")
                    return self._launch_directory(chosen_match['path'])
                elif chosen_match['type'] == 'web_service':
                    logger.debug(f"SmartLauncher: Launching web_service: {chosen_match['path']} in browser={browser}")
                    return self._launch_web_service(chosen_match['path'], browser)
                elif chosen_match['type'] == 'file':
                    logger.debug(f"SmartLauncher: Launching file: {chosen_match['path']}")
                    return self._launch_file(chosen_match['path'])

            # Present options to user
            return ToolResult(
                success=True,
                data={
                    "question": f"Encontré {len(all_matches)} opciones para '{final_query}'. ¿Cuál quieres abrir?",
                    "options": [{"label": f"{i+1}. {m['display']}", "value": i+1} for i, m in enumerate(all_matches)],
                    "matches": all_matches,
                    "interactive_type": "smart_launch_choice",
                    "original_query": final_query,
                    "browser": browser
                },
                metadata={"requires_confirmation": True}
            )

        # Launch based on type (single match)
        if resource_type == 'native_app' and resolved_value:
            return self._launch_native_app(resolved_value)

        elif resource_type == 'directory' and resolved_value:
            return self._launch_directory(resolved_value)

        elif resource_type == 'web_service' and resolved_value:
            return self._launch_web_service(resolved_value, browser)

        elif resource_type == 'file' and resolved_value:
            return self._launch_file(resolved_value)

        else:
            # Unknown resource
            # If user said "abre X", DON'T search - try fuzzy matching instead
            if has_open_keyword:
                logger.warning(f"User said 'abre {final_query}' but resource not found")

                # Try fuzzy matching with known apps/directories
                from difflib import get_close_matches

                # Get all known app names
                all_known = []
                all_known.extend(self.APP_ALIASES.keys())
                all_known.extend(self.WEB_SERVICES.keys())

                # Get similar matches
                similar = get_close_matches(final_query, all_known, n=3, cutoff=0.6)

                if similar:
                    logger.info(f"Found similar apps: {similar}")
                    return ToolResult(
                        success=False,
                        error=f"No encontré '{final_query}'. ¿Quisiste decir alguno de estos?: {', '.join(similar)}",
                        data={
                            "not_found": True,
                            "query": final_query,
                            "suggestions": similar
                        }
                    )
                else:
                    # No similar matches
                    return ToolResult(
                        success=False,
                        error=f"No encontré ninguna app, carpeta o sitio web llamado '{final_query}'",
                        data={
                            "not_found": True,
                            "query": final_query
                        }
                    )
            else:
                # No "abre" keyword - fallback to Google search
                logger.info(f"No resource found for '{final_query}', falling back to Google search")
                import urllib.parse
                encoded_query = urllib.parse.quote(final_query)
                google_url = f"https://www.google.com/search?q={encoded_query}"

                # Launch Google search
                result = self._launch_web_service(google_url, browser)
                if result.success:
                    result.data['search_fallback'] = True
                    result.data['search_query'] = final_query

                return result

    def _validate_query(self, query: str) -> bool:
        """Validate if query looks reasonable or like gibberish.

        Args:
            query: Cleaned query string

        Returns:
            True if query looks valid, False if gibberish/nonsense
        """
        import re

        # Empty or too short
        if not query or len(query) < 2:
            return False

        # Only special characters
        if re.match(r'^[^\w\s]+$', query):
            return False

        # Too many consecutive consonants (likely gibberish)
        # e.g., "jamboree" is ok, but "xzqwtrf" is gibberish
        words = query.split()
        for word in words:
            # Check for 5+ consecutive consonants
            if re.search(r'[bcdfghjklmnpqrstvwxyz]{5,}', word.lower()):
                logger.debug(f"Word '{word}' has too many consecutive consonants")
                return False

        # Too many words without meaning (heuristic: >4 random-looking words)
        # e.g., "jamboree youtube y mujer gitana" = 5 words, seems nonsensical
        if len(words) > 4:
            # Check if it looks like multiple unrelated concepts
            # This is a simple heuristic - can be improved with NLP
            logger.debug(f"Query has {len(words)} words, checking coherence...")

            # If query contains "y" (and), split and check both parts
            if ' y ' in query:
                parts = query.split(' y ')
                # Each part should be reasonable (1-3 words)
                for part in parts:
                    part_words = part.strip().split()
                    if len(part_words) > 3:
                        logger.debug(f"Part '{part}' has too many words ({len(part_words)})")
                        return False

        # Specific gibberish patterns
        gibberish_patterns = [
            r'\b\w{15,}\b',  # Single word >15 chars (likely typo/gibberish)
            r'^\d+$',  # Only numbers (ambiguous)
        ]

        for pattern in gibberish_patterns:
            if re.search(pattern, query):
                logger.debug(f"Query matches gibberish pattern: {pattern}")
                return False

        # Passed all checks
        return True
