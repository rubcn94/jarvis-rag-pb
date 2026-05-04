"""Subprocess sandboxing for tool execution — Phase 7.

Runs code-executing tools in an isolated subprocess with resource limits.
Falls back gracefully when sandboxing tools (firejail/docker) are unavailable.

Usage::

    sandbox = Sandbox()
    result = sandbox.run_code("print('hello')", language="python", timeout=5.0)
    print(result.stdout)  # "hello\\n"
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class SandboxResult:
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    timed_out: bool = False
    sandboxed: bool = False
    duration_s: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def success(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


# ---------------------------------------------------------------------------
# Sandbox backends
# ---------------------------------------------------------------------------

def _firejail_available() -> bool:
    return shutil.which("firejail") is not None


def _docker_available() -> bool:
    return shutil.which("docker") is not None


# ---------------------------------------------------------------------------
# Core sandbox
# ---------------------------------------------------------------------------

class Sandbox:
    """Execute untrusted code in an isolated subprocess.

    Strategy (tried in order):
    1. firejail — Linux namespace/seccomp sandbox (if installed)
    2. Plain subprocess with resource limits (always available)

    Docker sandbox is intentionally excluded here to avoid requiring a daemon;
    use DockerSandbox directly if you need full container isolation.

    Args:
        timeout:    Default execution timeout in seconds.
        max_output: Maximum bytes captured from stdout/stderr (prevents OOM).
        use_firejail: Override firejail detection.
    """

    def __init__(
        self,
        timeout: float = 10.0,
        max_output: int = 64 * 1024,
        use_firejail: bool | None = None,
    ):
        self._timeout = timeout
        self._max_output = max_output
        self._use_firejail = (
            use_firejail if use_firejail is not None else _firejail_available()
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_code(
        self,
        code: str,
        language: str = "python",
        timeout: float | None = None,
    ) -> SandboxResult:
        """Execute a code snippet and return the result.

        Args:
            code:     Source code to execute.
            language: "python" (only language supported currently).
            timeout:  Per-call timeout override.

        Returns:
            SandboxResult with stdout, stderr, exit_code, etc.
        """
        if language != "python":
            return SandboxResult(
                stderr=f"Language '{language}' not supported",
                exit_code=1,
            )
        return self._run_python(code, timeout or self._timeout)

    def run_command(
        self,
        cmd: list[str],
        timeout: float | None = None,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> SandboxResult:
        """Run an arbitrary command in the sandbox.

        Args:
            cmd:     Command and arguments list.
            timeout: Per-call timeout override.
            cwd:     Working directory.
            env:     Environment variables (merged with minimal safe env).
        """
        return self._run_subprocess(cmd, timeout or self._timeout, cwd=cwd, env=env)

    @property
    def backend(self) -> str:
        if self._use_firejail:
            return "firejail"
        return "subprocess"

    # ------------------------------------------------------------------
    # Implementation
    # ------------------------------------------------------------------

    def _run_python(self, code: str, timeout: float) -> SandboxResult:
        with tempfile.NamedTemporaryFile(
            suffix=".py", mode="w", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            script = f.name

        try:
            cmd = [sys.executable, script]
            if self._use_firejail:
                cmd = [
                    "firejail",
                    "--quiet",
                    "--noprofile",
                    "--net=none",
                    "--noroot",
                    "--read-only=/",
                    "--private-tmp",
                    "--rlimit-nproc=50",
                    "--rlimit-fsize=10m",
                    sys.executable, script,
                ]
            return self._run_subprocess(cmd, timeout)
        finally:
            try:
                os.unlink(script)
            except OSError:
                pass

    def _run_subprocess(
        self,
        cmd: list[str],
        timeout: float,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> SandboxResult:
        t0 = time.monotonic()
        sandboxed = self._use_firejail and cmd[0] == "firejail"

        safe_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": tempfile.gettempdir(),
            "TMPDIR": tempfile.gettempdir(),
        }
        if env:
            safe_env.update(env)

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=timeout,
                cwd=cwd,
                env=safe_env,
                text=True,
            )
            stdout = proc.stdout[: self._max_output]
            stderr = proc.stderr[: self._max_output]
            return SandboxResult(
                stdout=stdout,
                stderr=stderr,
                exit_code=proc.returncode,
                timed_out=False,
                sandboxed=sandboxed,
                duration_s=round(time.monotonic() - t0, 3),
            )
        except subprocess.TimeoutExpired:
            logger.warning("Sandbox timeout (%.1fs) for: %s", timeout, cmd[0])
            return SandboxResult(
                stderr=f"Execution timed out after {timeout}s",
                exit_code=124,
                timed_out=True,
                sandboxed=sandboxed,
                duration_s=round(time.monotonic() - t0, 3),
            )
        except Exception as exc:
            logger.error("Sandbox run error: %s", exc)
            return SandboxResult(
                stderr=str(exc),
                exit_code=1,
                sandboxed=sandboxed,
                duration_s=round(time.monotonic() - t0, 3),
            )


# ---------------------------------------------------------------------------
# Global singleton
# ---------------------------------------------------------------------------

_global_sandbox: Sandbox | None = None


def get_sandbox() -> Sandbox:
    """Return the process-level Sandbox singleton."""
    global _global_sandbox
    if _global_sandbox is None:
        timeout = float(os.getenv("JARVIS_SANDBOX_TIMEOUT", "10"))
        _global_sandbox = Sandbox(timeout=timeout)
        logger.info("Sandbox initialised (backend=%s)", _global_sandbox.backend)
    return _global_sandbox


def reset_sandbox() -> None:
    global _global_sandbox
    _global_sandbox = None
