"""Shell command execution tool."""
import logging
import platform
import shlex
import subprocess
from typing import Any

logger = logging.getLogger(__name__)


class ShellTool:
    """Execute shell commands safely."""

    def __init__(self, validator=None):
        """
        Initialize shell tool.

        Args:
            validator: SecurityValidator instance
        """
        self.validator = validator
        self.is_windows = platform.system() == "Windows"

    def execute(self, command: str, timeout: int = 30, require_confirmation: bool = False) -> dict[str, Any]:
        """
        Execute shell command.

        Args:
            command: Command to execute
            timeout: Timeout in seconds
            require_confirmation: If True, return without executing (for user confirmation)

        Returns:
            {
                "success": bool,
                "stdout": str,
                "stderr": str,
                "returncode": int,
                "error": str (if failed)
            }
        """
        # Validate command
        if self.validator:
            is_valid, error_msg = self.validator.validate_command(command)
            if not is_valid:
                return {
                    "success": False,
                    "stdout": "",
                    "stderr": "",
                    "returncode": -1,
                    "error": error_msg
                }

            # Check if requires confirmation
            if error_msg and error_msg.startswith("REQUIRE_CONFIRMATION"):
                if not require_confirmation:
                    return {
                        "success": False,
                        "stdout": "",
                        "stderr": "",
                        "returncode": -1,
                        "error": "Este comando requiere confirmación del usuario",
                        "requires_confirmation": True,
                        "command": command
                    }

        # Execute command
        try:
            logger.info(f"Executing: {command}")

            # Use shell=True on Windows for built-in commands
            # Use shell=False on Unix for security
            if self.is_windows:
                result = subprocess.run(
                    command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=timeout
                )
            else:
                # Split command safely on Unix
                args = shlex.split(command)
                result = subprocess.run(
                    args,
                    capture_output=True,
                    text=True,
                    timeout=timeout
                )

            logger.info(f"Command completed with code: {result.returncode}")

            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode
            }

        except subprocess.TimeoutExpired:
            logger.error(f"Command timed out: {command}")
            return {
                "success": False,
                "stdout": "",
                "stderr": "",
                "returncode": -1,
                "error": f"Comando excedió el timeout de {timeout}s"
            }
        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            return {
                "success": False,
                "stdout": "",
                "stderr": "",
                "returncode": -1,
                "error": str(e)
            }

    def execute_script(self, script_path: str, timeout: int = 60) -> dict[str, Any]:
        """
        Execute script file.

        Args:
            script_path: Path to script
            timeout: Timeout in seconds

        Returns:
            Execution result dict
        """
        if self.is_windows:
            # Try to detect script type
            if script_path.endswith('.bat') or script_path.endswith('.cmd'):
                command = f'cmd /c "{script_path}"'
            elif script_path.endswith('.ps1'):
                command = f'powershell -ExecutionPolicy Bypass -File "{script_path}"'
            elif script_path.endswith('.py'):
                command = f'python "{script_path}"'
            else:
                command = f'"{script_path}"'
        else:
            # Unix: make sure it's executable
            command = f'bash "{script_path}"'

        return self.execute(command, timeout=timeout)
