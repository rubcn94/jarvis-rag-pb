"""Application control tools for JARVIS."""

import logging
import os
import subprocess
import sys
from pathlib import Path

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ToolResult

logger = logging.getLogger(__name__)


class OpenApplicationTool(BaseTool):
    """Tool for opening/launching applications.

    Supports Windows applications, common browsers, and executables.
    Also supports opening URLs in specific browsers.
    """

    # Common websites/services to URL mapping
    COMMON_SITES = {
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
        'spotify': 'https://open.spotify.com',
        'chatgpt': 'https://chat.openai.com',
        'claude': 'https://claude.ai',
        'google': 'https://www.google.com',
        'maps': 'https://maps.google.com',
        'drive': 'https://drive.google.com',
        'docs': 'https://docs.google.com',
    }

    # Common application mappings (Windows)
    APP_ALIASES = {
        # Browsers
        'brave': [
            r'C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe',
            r'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe',
            'brave',
        ],
        'chrome': [
            r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
            'chrome',
        ],
        'firefox': [
            r'C:\Program Files\Mozilla Firefox\firefox.exe',
            r'C:\Program Files (x86)\Mozilla Firefox\firefox.exe',
            'firefox',
        ],
        'edge': ['msedge', 'microsoft-edge:'],

        # Common apps
        'notepad': ['notepad.exe'],
        'calculator': ['calc.exe'],
        'explorer': ['explorer.exe'],
        'cmd': ['cmd.exe'],
        'powershell': ['powershell.exe'],
        'terminal': ['wt.exe'],  # Windows Terminal

        # Dev tools
        'vscode': ['code'],
        'pycharm': ['pycharm64.exe'],

        # Media
        'spotify': [
            r'C:\Users\{username}\AppData\Roaming\Spotify\Spotify.exe',
            'spotify',
        ],
        'vlc': [
            r'C:\Program Files\VideoLAN\VLC\vlc.exe',
            r'C:\Program Files (x86)\VideoLAN\VLC\vlc.exe',
        ],
    }

    @property
    def name(self) -> str:
        return "open_application"

    @property
    def description(self) -> str:
        return "Open or launch an application by name. Supports common apps like browsers, text editors, etc."

    def parameters(self) -> list:
        from ..tool_registry import ParameterType, ToolParameter
        return [
            ToolParameter(
                name="app_name",
                type=ParameterType.STRING,
                description="Name of the application to open (e.g., 'brave', 'chrome', 'notepad')",
                required=True
            ),
            ToolParameter(
                name="args",
                type=ParameterType.STRING,
                description="Optional arguments/URL to pass to the application",
                required=False
            ),
            ToolParameter(
                name="site_name",
                type=ParameterType.STRING,
                description="Optional site name to open in browser (e.g., 'netflix', 'youtube')",
                required=False
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE

    @property
    def category(self) -> str:
        return "system"

    def _resolve_site_to_url(self, site_name: str) -> str | None:
        """Resolve site name to URL.

        Args:
            site_name: Site name (e.g., 'netflix', 'youtube')

        Returns:
            URL if found, None otherwise
        """
        site_lower = site_name.lower()

        # Check common sites
        if site_lower in self.COMMON_SITES:
            return self.COMMON_SITES[site_lower]

        # If it looks like a URL already, return as-is
        if site_name.startswith('http://') or site_name.startswith('https://'):
            return site_name

        # If it has a domain extension, assume it's a URL
        if any(ext in site_name.lower() for ext in ['.com', '.org', '.net', '.io', '.ai', '.es']):
            # Add https:// if missing
            if not site_name.startswith('http'):
                return f'https://{site_name}'
            return site_name

        return None

    def _resolve_app_path(self, app_name: str) -> str | None:
        """Resolve application name to executable path.

        Args:
            app_name: Application name or alias

        Returns:
            Resolved path or command, or None if not found
        """
        app_lower = app_name.lower()

        # Check if it's a known alias
        if app_lower in self.APP_ALIASES:
            paths = self.APP_ALIASES[app_lower]

            for path in paths:
                # Replace {username} placeholder
                if '{username}' in path:
                    path = path.replace('{username}', os.getenv('USERNAME', ''))

                # Check if it's a file path
                if os.path.exists(path):
                    return path

            # Return the last entry as fallback (usually the command name)
            return paths[-1]

        # Try as direct path
        if os.path.exists(app_name):
            return app_name

        # Return as-is (assume it's in PATH)
        return app_name

    def execute(self, app_name: str, args: str | None = None, site_name: str | None = None) -> ToolResult:
        """Execute the application launch.

        Args:
            app_name: Application name or path
            args: Optional arguments or URL
            site_name: Optional site name to resolve to URL (e.g., 'netflix', 'youtube')

        Returns:
            ToolResult with launch status
        """
        try:
            # If site_name is provided, resolve it to URL and use as args
            if site_name:
                url = self._resolve_site_to_url(site_name)
                if url:
                    args = url
                    logger.info(f"Resolved site '{site_name}' to URL: {url}")
                else:
                    return ToolResult(
                        success=False,
                        error=f"No pude encontrar la URL para '{site_name}'. Intenta con la URL completa."
                    )

            # Resolve application path
            resolved_path = self._resolve_app_path(app_name)

            if not resolved_path:
                return ToolResult(
                    success=False,
                    error=f"Application '{app_name}' not found"
                )

            # Build command
            cmd = [resolved_path]
            if args:
                cmd.append(args)

            logger.info(f"Launching application: {cmd}")

            # Launch application (detached process)
            if sys.platform == 'win32':
                # Windows: use CREATE_NEW_PROCESS_GROUP to detach
                subprocess.Popen(
                    cmd,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                )
            else:
                # Linux/Mac: use nohup equivalent
                subprocess.Popen(
                    cmd,
                    start_new_session=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                )

            result_msg = f"✓ Opened {app_name}"
            if site_name:
                result_msg += f" with {site_name}"
            elif args:
                result_msg += f" with: {args}"

            return ToolResult(
                success=True,
                data={"application": app_name, "command": cmd, "site": site_name or args}
            )

        except FileNotFoundError:
            return ToolResult(
                success=False,
                error=f"Application '{app_name}' not found in system"
            )
        except PermissionError:
            return ToolResult(
                success=False,
                error=f"Permission denied to launch '{app_name}'"
            )
        except Exception as e:
            logger.error(f"Error launching application: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to launch application: {str(e)}"
            )


class CloseApplicationTool(BaseTool):
    """Tool for closing/terminating applications."""

    @property
    def name(self) -> str:
        return "close_application"

    @property
    def description(self) -> str:
        return "Close or terminate a running application by name or process ID."

    def parameters(self) -> list:
        from ..tool_registry import ParameterType, ToolParameter
        return [
            ToolParameter(
                name="identifier",
                type=ParameterType.STRING,
                description="Application name (e.g., 'brave', 'chrome') or process ID",
                required=True
            ),
            ToolParameter(
                name="force",
                type=ParameterType.BOOLEAN,
                description="Force kill the process (default: False)",
                required=False,
                default=False
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE

    @property
    def category(self) -> str:
        return "system"

    def execute(self, identifier: str, force: bool = False) -> ToolResult:
        """Execute the application termination.

        Args:
            identifier: App name or PID
            force: Whether to force kill

        Returns:
            ToolResult with termination status
        """
        try:
            import psutil

            # Try as PID first
            try:
                pid = int(identifier)
                process = psutil.Process(pid)
            except (ValueError, psutil.NoSuchProcess):
                # Not a PID, search by name
                identifier_lower = identifier.lower()
                process = None

                for proc in psutil.process_iter(['name', 'exe']):
                    try:
                        name = proc.info['name'].lower()
                        # Match exact name or common patterns
                        if (identifier_lower in name or
                            name.startswith(identifier_lower) or
                            identifier_lower in str(proc.info.get('exe', '')).lower()):
                            process = proc
                            break
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue

                if not process:
                    return ToolResult(
                        success=False,
                        error=f"No running process found for '{identifier}'"
                    )

            # Terminate process
            process_name = process.name()
            pid = process.pid

            if force:
                process.kill()
                logger.info(f"Killed process {process_name} (PID: {pid})")
            else:
                process.terminate()
                logger.info(f"Terminated process {process_name} (PID: {pid})")

            return ToolResult(
                success=True,
                data={
                    "process_name": process_name,
                    "pid": pid,
                    "forced": force
                }
            )

        except psutil.NoSuchProcess:
            return ToolResult(
                success=False,
                error=f"Process '{identifier}' not found or already terminated"
            )
        except psutil.AccessDenied:
            return ToolResult(
                success=False,
                error=f"Permission denied to terminate '{identifier}'"
            )
        except Exception as e:
            logger.error(f"Error terminating application: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to terminate application: {str(e)}"
            )


class DirectorySearchMixin:
    """Mixin for tools that need directory search functionality."""

    def _find_directory(self, directory_name: str) -> str | None:
        """Use find_directory tool to search for directory.

        Args:
            directory_name: Name of directory to find

        Returns:
            Path if found, None otherwise
        """
        if not hasattr(self, 'tool_registry') or not self.tool_registry:
            return None

        try:
            result = self.tool_registry.execute_tool(
                "find_directory",
                directory_name=directory_name,
                max_results=1,  # Only need first match
                search_depth=4
            )

            if result.success and result.data and result.data.get('results'):
                return result.data['results'][0]
        except Exception as e:
            logger.debug(f"Dynamic search failed: {e}")

        return None


class OpenDirectoryTool(DirectorySearchMixin, BaseTool):
    """Tool for opening directories/folders in file explorer.

    Supports both absolute paths and dynamic directory search.
    """

    def __init__(self, tool_registry=None):
        """Initialize with optional tool registry for dynamic search.

        Args:
            tool_registry: ToolRegistry instance to use find_directory
        """
        self.tool_registry = tool_registry

    @property
    def name(self) -> str:
        return "open_directory"

    @property
    def description(self) -> str:
        return "Abre un directorio/carpeta en el explorador de archivos. Acepta rutas absolutas, relativas o nombres de carpeta (búsqueda dinámica)."

    def parameters(self) -> list:
        from ..tool_registry import ParameterType, ToolParameter
        return [
            ToolParameter(
                name="path",
                type=ParameterType.STRING,
                description="Ruta o nombre del directorio (ej: 'C:\\Users\\cra\\Proyectos', '.' o 'GymTracker')",
                required=True
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.READ  # Solo lectura, no ejecuta código

    @property
    def category(self) -> str:
        return "file"

    def execute(self, path: str) -> ToolResult:
        """Execute directory opening.

        Args:
            path: Directory path or name to open

        Returns:
            ToolResult with open status
        """
        try:
            # Try to resolve as path first
            resolved_path = Path(path).resolve()

            # If path doesn't exist, try dynamic search
            if not resolved_path.exists():
                logger.info(f"Path not found, trying dynamic search for: {path}")
                found_path = self._find_directory(path)

                if found_path:
                    resolved_path = Path(found_path)
                    logger.info(f"Found directory via dynamic search: {resolved_path}")
                else:
                    return ToolResult(
                        success=False,
                        error=f"Directorio no encontrado: {path}"
                    )

            # Validate it's a directory
            if not resolved_path.is_dir():
                return ToolResult(
                    success=False,
                    error=f"La ruta no es un directorio: {path}"
                )

            logger.info(f"Opening directory: {resolved_path}")

            # Open directory in file explorer
            if sys.platform == 'win32':
                # Windows: use explorer.exe
                os.startfile(str(resolved_path))
            elif sys.platform == 'darwin':
                # macOS: use open command
                subprocess.Popen(['open', str(resolved_path)])
            else:
                # Linux: try xdg-open
                subprocess.Popen(['xdg-open', str(resolved_path)])

            return ToolResult(
                success=True,
                data={
                    "path": str(resolved_path),
                    "type": "directory"
                }
            )

        except FileNotFoundError:
            return ToolResult(
                success=False,
                error=f"Directorio no encontrado: {path}"
            )
        except PermissionError:
            return ToolResult(
                success=False,
                error=f"Permiso denegado para abrir: {path}"
            )
        except Exception as e:
            logger.error(f"Error opening directory: {e}")
            return ToolResult(
                success=False,
                error=f"Error al abrir directorio: {str(e)}"
            )


class OpenClaudeCodeTool(DirectorySearchMixin, BaseTool):
    """Tool for opening Claude Code (CLI) in a specific directory.

    Supports both absolute paths and dynamic directory search.
    """

    def __init__(self, tool_registry=None):
        """Initialize with optional tool registry for dynamic search.

        Args:
            tool_registry: ToolRegistry instance to use find_directory
        """
        self.tool_registry = tool_registry

    @property
    def name(self) -> str:
        return "open_claude_code"

    @property
    def description(self) -> str:
        return "Abre Claude Code en un directorio específico en una nueva terminal/consola. Acepta rutas absolutas, relativas o nombres de carpeta (búsqueda dinámica)."

    def parameters(self) -> list:
        from ..tool_registry import ParameterType, ToolParameter
        return [
            ToolParameter(
                name="path",
                type=ParameterType.STRING,
                description="Ruta o nombre del directorio (ej: 'C:\\Users\\cra\\Proyectos', '.' o 'GymTracker')",
                required=True
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE  # Ejecuta comando en terminal

    @property
    def category(self) -> str:
        return "system"

    def execute(self, path: str) -> ToolResult:
        """Execute Claude Code opening in directory.

        Args:
            path: Directory path or name to open Claude Code in

        Returns:
            ToolResult with execution status
        """
        try:
            # Try to resolve as path first
            resolved_path = Path(path).resolve()

            # If path doesn't exist, try dynamic search
            if not resolved_path.exists():
                logger.info(f"Path not found, trying dynamic search for: {path}")
                found_path = self._find_directory(path)

                if found_path:
                    resolved_path = Path(found_path)
                    logger.info(f"Found directory via dynamic search: {resolved_path}")
                else:
                    return ToolResult(
                        success=False,
                        error=f"Directorio no encontrado: {path}"
                    )

            # Validate it's a directory
            if not resolved_path.is_dir():
                return ToolResult(
                    success=False,
                    error=f"La ruta no es un directorio: {path}"
                )

            logger.info(f"Opening Claude Code in: {resolved_path}")

            # Open Claude Code in new terminal
            if sys.platform == 'win32':
                # Windows: Open PowerShell/CMD and run claude-code CLI
                # Use 'claude' command (the actual CLI name, not 'claude-code')
                cmd = [
                    'powershell',
                    '-NoExit',
                    '-Command',
                    f'cd "{resolved_path}"; claude'
                ]

                try:
                    subprocess.Popen(
                        cmd,
                        creationflags=subprocess.CREATE_NEW_CONSOLE,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                    )
                except FileNotFoundError:
                    # Fallback to CMD
                    safe_path = str(resolved_path).replace('"', '').replace("'", '')
                    subprocess.Popen(
                        ["cmd", "/c", f'start cmd /k "cd /d \\"{safe_path}\\" && claude"'],
                        shell=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                    )

            elif sys.platform == 'darwin':
                # macOS: Open Terminal and run claude-code
                script = f'''
                tell application "Terminal"
                    do script "cd '{resolved_path}' && claude-code"
                    activate
                end tell
                '''
                subprocess.Popen(['osascript', '-e', script])

            else:
                # Linux: Open terminal emulator
                # Try common terminal emulators
                terminals = ['gnome-terminal', 'konsole', 'xterm']
                for term in terminals:
                    try:
                        subprocess.Popen([
                            term,
                            '--',
                            'bash',
                            '-c',
                            f'cd "{resolved_path}" && claude-code; exec bash'
                        ])
                        break
                    except FileNotFoundError:
                        continue

            return ToolResult(
                success=True,
                data={
                    "path": str(resolved_path),
                    "command": "claude-code",
                    "terminal": "new"
                }
            )

        except FileNotFoundError:
            return ToolResult(
                success=False,
                error=f"Directorio no encontrado: {path}"
            )
        except PermissionError:
            return ToolResult(
                success=False,
                error=f"Permiso denegado para abrir: {path}"
            )
        except Exception as e:
            logger.error(f"Error opening Claude Code: {e}")
            return ToolResult(
                success=False,
                error=f"Error al abrir Claude Code: {str(e)}"
            )


class OpenConsoleTool(DirectorySearchMixin, BaseTool):
    """Tool for opening a console (PowerShell/CMD/Terminal) in a specific directory.

    Supports both absolute paths and dynamic directory search.
    """

    def __init__(self, tool_registry=None):
        """Initialize with optional tool registry for dynamic search.

        Args:
            tool_registry: ToolRegistry instance to use find_directory
        """
        self.tool_registry = tool_registry

    @property
    def name(self) -> str:
        return "open_console"

    @property
    def description(self) -> str:
        return "Abre una consola (PowerShell, CMD o Terminal) en un directorio específico. Acepta rutas absolutas, relativas o nombres de carpeta (búsqueda dinámica)."

    def parameters(self) -> list:
        from ..tool_registry import ParameterType, ToolParameter
        return [
            ToolParameter(
                name="path",
                type=ParameterType.STRING,
                description="Ruta o nombre del directorio (ej: 'C:\\Users\\cra\\Proyectos', '.' o 'GymTracker'). Por defecto: directorio actual",
                required=False
            ),
            ToolParameter(
                name="console_type",
                type=ParameterType.STRING,
                description="Tipo de consola: 'powershell', 'cmd', 'wt' (Windows Terminal). Por defecto: 'powershell'",
                required=False
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE

    @property
    def category(self) -> str:
        return "system"

    def execute(self, path: str = ".", console_type: str = "powershell") -> ToolResult:
        """Execute console opening in directory.

        Args:
            path: Directory path or name (default: current directory)
            console_type: Type of console to open (default: powershell)

        Returns:
            ToolResult with execution status
        """
        try:
            # Try to resolve as path first
            resolved_path = Path(path).resolve()

            # If path doesn't exist, try dynamic search
            if not resolved_path.exists():
                logger.info(f"Path not found, trying dynamic search for: {path}")
                found_path = self._find_directory(path)

                if found_path:
                    resolved_path = Path(found_path)
                    logger.info(f"Found directory via dynamic search: {resolved_path}")
                else:
                    return ToolResult(
                        success=False,
                        error=f"Directorio no encontrado: {path}"
                    )

            # Validate it's a directory
            if not resolved_path.is_dir():
                return ToolResult(
                    success=False,
                    error=f"La ruta no es un directorio: {path}"
                )

            logger.info(f"Opening {console_type} console in: {resolved_path}")

            # Open console based on platform
            if sys.platform == 'win32':
                console_lower = console_type.lower()

                if console_lower == 'wt' or console_lower == 'windows terminal':
                    # Windows Terminal
                    cmd = ['wt.exe', '-d', str(resolved_path)]
                elif console_lower == 'cmd':
                    # CMD
                    safe_path = str(resolved_path).replace('"', '').replace("'", '')
                    subprocess.Popen(
                        ["cmd", "/c", f'start cmd /k "cd /d \\"{safe_path}\\""'],
                        shell=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    return ToolResult(
                        success=True,
                        data={"path": str(resolved_path), "console": "cmd"}
                    )
                else:
                    # PowerShell (default)
                    cmd = ['powershell', '-NoExit', '-Command', f'cd "{resolved_path}"']

                subprocess.Popen(
                    cmd,
                    creationflags=subprocess.CREATE_NEW_CONSOLE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                )

            elif sys.platform == 'darwin':
                # macOS: Open Terminal
                script = f'''
                tell application "Terminal"
                    do script "cd '{resolved_path}'"
                    activate
                end tell
                '''
                subprocess.Popen(['osascript', '-e', script])

            else:
                # Linux: Open terminal emulator
                terminals = ['gnome-terminal', 'konsole', 'xterm']
                for term in terminals:
                    try:
                        subprocess.Popen([term, '--working-directory', str(resolved_path)])
                        break
                    except FileNotFoundError:
                        continue

            return ToolResult(
                success=True,
                data={
                    "path": str(resolved_path),
                    "console": console_type
                }
            )

        except FileNotFoundError:
            return ToolResult(
                success=False,
                error=f"Directorio no encontrado: {path}"
            )
        except PermissionError:
            return ToolResult(
                success=False,
                error=f"Permiso denegado para abrir: {path}"
            )
        except Exception as e:
            logger.error(f"Error opening console: {e}")
            return ToolResult(
                success=False,
                error=f"Error al abrir consola: {str(e)}"
            )


