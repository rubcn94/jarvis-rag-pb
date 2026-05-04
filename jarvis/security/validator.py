"""Security layer for command validation."""
import logging
import re

from jarvis.config import JarvisConfig

logger = logging.getLogger(__name__)


class SecurityValidator:
    """Validates commands before execution."""

    def __init__(self, config: JarvisConfig):
        self.config = config

    def validate_command(self, command: str) -> tuple[bool, str | None]:
        """
        Validate if a command is safe to execute.

        Args:
            command: Command to validate

        Returns:
            (is_valid, error_message)
        """
        command_lower = command.lower().strip()

        # Check for dangerous patterns
        for dangerous in self.config.dangerous_commands:
            if dangerous.lower() in command_lower:
                logger.warning(f"Blocked dangerous command: {command}")
                return False, f"Comando bloqueado por seguridad: contiene '{dangerous}'"

        # Check for command injection patterns
        injection_patterns = [
            r';.*rm\s',  # command chaining with rm
            r'\|.*rm\s',  # piping to rm
            r'&&.*rm\s',  # conditional execution with rm
            r'>\s*/dev/',  # writing to device files
            r'curl.*\|\s*sh',  # curl pipe to shell
            r'wget.*\|\s*sh',  # wget pipe to shell
        ]

        for pattern in injection_patterns:
            if re.search(pattern, command_lower):
                logger.warning(f"Blocked potential injection: {command}")
                return False, "Comando bloqueado: patrón sospechoso detectado"

        # Check if command requires confirmation
        for confirm_cmd in self.config.require_confirmation:
            if confirm_cmd.lower() in command_lower:
                return True, f"REQUIRE_CONFIRMATION:{confirm_cmd}"

        # If we got here, command is safe
        return True, None

    def sanitize_argument(self, arg: str) -> str:
        """
        Sanitize command argument.

        Args:
            arg: Argument to sanitize

        Returns:
            Sanitized argument
        """
        # Remove potentially dangerous characters
        dangerous_chars = [';', '|', '&', '$', '`', '\n', '\r']
        sanitized = arg
        for char in dangerous_chars:
            sanitized = sanitized.replace(char, '')

        return sanitized.strip()

    def is_path_safe(self, path: str) -> bool:
        """
        Check if a file path is safe to access.

        Args:
            path: Path to validate

        Returns:
            True if safe, False otherwise
        """
        # Block access to sensitive directories
        sensitive_dirs = [
            '/etc/shadow',
            '/etc/passwd',
            'C:\\Windows\\System32\\config',
            '.ssh/id_rsa',
            '.aws/credentials',
        ]

        path_lower = path.lower()
        for sensitive in sensitive_dirs:
            if sensitive.lower() in path_lower:
                logger.warning(f"Blocked access to sensitive path: {path}")
                return False

        return True
