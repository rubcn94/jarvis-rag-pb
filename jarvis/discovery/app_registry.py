"""Application Registry - Auto-discovers installed applications.

Cross-platform application discovery:
- Windows: Registry + Start Menu + Common paths
- Linux: .desktop files
- macOS: /Applications
"""

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


class ApplicationRegistry:
    """Auto-discovers and manages installed applications."""

    def __init__(self, cache_path: str | None = None):
        """Initialize application registry.

        Args:
            cache_path: Path to cache file (default: ~/.jarvis/app_registry.json)
        """
        if cache_path is None:
            cache_dir = Path.home() / '.jarvis'
            cache_dir.mkdir(exist_ok=True)
            cache_path = str(cache_dir / 'app_registry.json')

        self.cache_path = cache_path
        self.apps: dict[str, list[str]] = {}
        self._load_cache()

    def discover_applications(self, force_refresh: bool = False) -> dict[str, list[str]]:
        """Discover all installed applications.

        Args:
            force_refresh: Force re-scan even if cache exists

        Returns:
            Dict mapping app names to lists of executable paths
        """
        if self.apps and not force_refresh:
            logger.info(f"Using cached applications ({len(self.apps)} apps)")
            return self.apps

        logger.info("Discovering installed applications...")

        if sys.platform == 'win32':
            self.apps = self._discover_windows_apps()
        elif sys.platform == 'darwin':
            self.apps = self._discover_macos_apps()
        else:
            self.apps = self._discover_linux_apps()

        self._save_cache()
        logger.info(f"Discovered {len(self.apps)} applications")
        return self.apps

    def _discover_browsers(self) -> dict[str, list[str]]:
        """Discover installed web browsers (Windows, macOS, Linux).

        Returns:
            Dict mapping browser names to executable paths
        """
        browsers = {}

        if sys.platform == 'win32':
            # Common browser paths on Windows
            browser_paths = {
                'brave': [
                    r'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe',
                    r'C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe',
                    Path.home() / 'AppData/Local/BraveSoftware/Brave-Browser/Application/brave.exe',
                ],
                'chrome': [
                    r'C:\Program Files\Google\Chrome\Application\chrome.exe',
                    r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
                    Path.home() / 'AppData/Local/Google/Chrome/Application/chrome.exe',
                ],
                'firefox': [
                    r'C:\Program Files\Mozilla Firefox\firefox.exe',
                    r'C:\Program Files (x86)\Mozilla Firefox\firefox.exe',
                ],
                'edge': [
                    r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
                    Path(os.environ.get('PROGRAMFILES(X86)', 'C:\\Program Files (x86)')) / 'Microsoft/Edge/Application/msedge.exe',
                ],
            }

            for browser_name, paths in browser_paths.items():
                for path in paths:
                    path_obj = Path(path)
                    if path_obj.exists() and path_obj.is_file():
                        if browser_name not in browsers:
                            browsers[browser_name] = []
                        browsers[browser_name].append(str(path_obj))
                        logger.debug(f"Discovered browser: {browser_name} at {path_obj}")
                        # Add msedge alias for Edge
                        if browser_name == 'edge':
                            browsers['msedge'] = browsers[browser_name]
                        break  # Only need first valid path per browser

        elif sys.platform == 'darwin':
            # macOS browser paths
            browser_apps = {
                'brave': '/Applications/Brave Browser.app',
                'chrome': '/Applications/Google Chrome.app',
                'firefox': '/Applications/Firefox.app',
                'safari': '/Applications/Safari.app',
            }
            for browser_name, app_path in browser_apps.items():
                if Path(app_path).exists():
                    browsers[browser_name] = [app_path]

        else:  # Linux
            # Common Linux browsers (via which command)
            browser_bins = ['brave-browser', 'google-chrome', 'firefox', 'chromium']
            for browser_bin in browser_bins:
                try:
                    result = subprocess.run(['which', browser_bin], capture_output=True, text=True)
                    if result.returncode == 0:
                        browser_path = result.stdout.strip()
                        # Map binary names to friendly names
                        friendly_name = browser_bin.replace('-browser', '').replace('google-', '')
                        browsers[friendly_name] = [browser_path]
                except:
                    pass

        return browsers

    def _discover_windows_apps(self) -> dict[str, list[str]]:
        """Discover applications on Windows."""
        apps = {}

        # 1. Discover browsers FIRST (high priority for "navegador" alias)
        browsers = self._discover_browsers()
        apps.update(browsers)

        # Add generic "navegador" alias pointing to default browser
        if browsers:
            # Priority: Brave > Chrome > Firefox > Edge
            for browser_name in ['brave', 'chrome', 'firefox', 'edge', 'msedge']:
                if browser_name in apps:
                    apps['navegador'] = apps[browser_name]
                    apps['browser'] = apps[browser_name]
                    logger.info(f"Set 'navegador' alias to {browser_name}")
                    break

        # 2. Common installation directories
        common_dirs = [
            Path("C:/Program Files"),
            Path("C:/Program Files (x86)"),
            Path.home() / "AppData/Local/Programs",
            Path.home() / "AppData/Roaming",
        ]

        for base_dir in common_dirs:
            if not base_dir.exists():
                continue

            try:
                # Search for .exe files (depth 2 max for performance)
                for exe_path in base_dir.rglob('*.exe'):
                    # Skip uninstallers, updaters, etc.
                    name_lower = exe_path.name.lower()
                    if any(skip in name_lower for skip in ['unins', 'update', 'install', 'setup', 'helper']):
                        continue

                    # Extract app name
                    app_name = exe_path.stem.lower()

                    if app_name not in apps:
                        apps[app_name] = []

                    apps[app_name].append(str(exe_path))

                    # Stop after first 2 levels to avoid deep recursion
                    if len(str(exe_path).split(os.sep)) > len(str(base_dir).split(os.sep)) + 2:
                        break

            except (PermissionError, OSError) as e:
                logger.debug(f"Cannot scan {base_dir}: {e}")
                continue

        # 2. Start Menu shortcuts
        start_menu_dirs = [
            Path("C:/ProgramData/Microsoft/Windows/Start Menu/Programs"),
            Path.home() / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs",
        ]

        for start_dir in start_menu_dirs:
            if not start_dir.exists():
                continue

            try:
                for lnk_file in start_dir.rglob('*.lnk'):
                    app_name = lnk_file.stem.lower()
                    # We can't easily resolve .lnk files without pywin32
                    # For now, just note they exist
                    if app_name not in apps:
                        apps[app_name] = [str(lnk_file)]
            except (PermissionError, OSError):
                continue

        # 3. Windows Store apps (via PowerShell) — capture Name + DisplayName
        try:
            ps_cmd = (
                'Get-AppxPackage | ForEach-Object { '
                '  $name = $_.Name; '
                '  $display = ""; '
                '  try { '
                '    $manifest = (Get-AppxPackageManifest $_).Package; '
                '    $display = $manifest.Properties.DisplayName; '
                '    if ($display -match "^ms-resource") { $display = "" } '
                '  } catch {} '
                '  "$name|||$display" '
                '}'
            )
            result = subprocess.run(
                ['powershell', '-Command', ps_cmd],
                capture_output=True, text=True, timeout=15
            )
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    line = line.strip()
                    if not line or '|||' not in line:
                        continue
                    parts = line.split('|||', 1)
                    pkg_name = parts[0].strip().lower()
                    display_name = parts[1].strip().lower() if len(parts) > 1 else ''

                    # Register by package name (e.g. microsoft.youtubeapp)
                    if pkg_name and pkg_name not in apps:
                        apps[pkg_name] = ['windows_store_app']

                    # Also register by display name (e.g. youtube) for fuzzy lookup
                    if display_name and display_name not in apps:
                        apps[display_name] = ['windows_store_app']

                    # Register by simplified name (strip publisher prefix)
                    for prefix in ['microsoft.', 'google.', 'amazon.', 'netflix.', 'spotify.']:
                        if pkg_name.startswith(prefix):
                            short_name = pkg_name[len(prefix):]
                            if short_name and short_name not in apps:
                                apps[short_name] = ['windows_store_app']
                            break
        except Exception:
            pass

        return apps

    def _discover_macos_apps(self) -> dict[str, list[str]]:
        """Discover applications on macOS."""
        apps = {}
        app_dirs = [Path("/Applications"), Path.home() / "Applications"]

        for app_dir in app_dirs:
            if not app_dir.exists():
                continue

            for app_path in app_dir.glob('*.app'):
                app_name = app_path.stem.lower()
                if app_name not in apps:
                    apps[app_name] = []
                apps[app_name].append(str(app_path))

        return apps

    def _discover_linux_apps(self) -> dict[str, list[str]]:
        """Discover applications on Linux."""
        apps = {}
        desktop_dirs = [
            Path("/usr/share/applications"),
            Path.home() / ".local/share/applications",
        ]

        for desktop_dir in desktop_dirs:
            if not desktop_dir.exists():
                continue

            for desktop_file in desktop_dir.glob('*.desktop'):
                # Parse .desktop file
                try:
                    with open(desktop_file, encoding='utf-8') as f:
                        content = f.read()

                    # Extract Exec line
                    for line in content.split('\n'):
                        if line.startswith('Exec='):
                            exec_cmd = line.split('=', 1)[1]
                            # Remove arguments (e.g., %U, %F)
                            exec_cmd = exec_cmd.split()[0]

                            # Get app name from filename
                            app_name = desktop_file.stem.lower()

                            if app_name not in apps:
                                apps[app_name] = []
                            apps[app_name].append(exec_cmd)
                            break
                except:
                    continue

        return apps

    def find_app(self, name: str) -> list[str] | None:
        """Find application by name.

        Args:
            name: Application name (case-insensitive)

        Returns:
            List of executable paths or None
        """
        name_lower = name.lower()

        # Exact match
        if name_lower in self.apps:
            return self.apps[name_lower]

        # Partial match
        for app_name, paths in self.apps.items():
            if name_lower in app_name or app_name in name_lower:
                return paths

        return None

    def _load_cache(self):
        """Load cached applications from file."""
        if not Path(self.cache_path).exists():
            return

        try:
            with open(self.cache_path, encoding='utf-8') as f:
                self.apps = json.load(f)
            logger.debug(f"Loaded {len(self.apps)} apps from cache")
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")

    def _save_cache(self):
        """Save discovered applications to cache."""
        try:
            with open(self.cache_path, 'w', encoding='utf-8') as f:
                json.dump(self.apps, f, indent=2)
            logger.debug(f"Saved {len(self.apps)} apps to cache")
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")

    def get_stats(self) -> dict[str, int]:
        """Get statistics about discovered applications.

        Returns:
            Dict with statistics
        """
        total_paths = sum(len(paths) for paths in self.apps.values())

        return {
            "total_apps": len(self.apps),
            "total_paths": total_paths,
            "cached": Path(self.cache_path).exists()
        }
