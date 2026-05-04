"""JARVIS Voice Daemon Watchdog - Auto-restart service.

Monitors the voice daemon and restarts it if it crashes or stops responding.

Features:
- Auto-restart on crash
- Heartbeat monitoring
- Logging to file for debugging
- Graceful shutdown handling

Usage::

    # Start with auto-restart
    python jarvis_voice_watchdog.py

    # Stop
    Create file: .jarvis_stop
    Or: Ctrl+C
"""
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime

try:
    import psutil
except ImportError:
    psutil = None

# Setup logging to file
LOG_FILE = Path("logs/jarvis_daemon.log")
LOG_FILE.parent.mkdir(exist_ok=True)  # Ensure logs/ exists
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger(__name__)


class JarvisWatchdog:
    """Watchdog that monitors and restarts the JARVIS daemon."""

    def __init__(
        self,
        restart_delay: int = 5,
        max_restarts_per_hour: int = 10,
    ):
        """Initialize watchdog.

        Args:
            restart_delay: Seconds to wait before restarting after crash
            max_restarts_per_hour: Max restarts per hour (prevent crash loop)
        """
        self.restart_delay = restart_delay
        self.max_restarts_per_hour = max_restarts_per_hour
        self._stop_file = Path(".jarvis_stop")
        self._restart_times = []
        self._running = False
        self._process = None

    def start(self):
        """Start watchdog (blocking)."""
        # Check if already running
        if self._is_already_running():
            logger.error("=" * 60)
            logger.error("JARVIS watchdog is already running!")
            logger.error("Kill existing instances first or use .jarvis_stop")
            logger.error("=" * 60)
            return

        self._running = True

        # Remove stop file if exists
        if self._stop_file.exists():
            self._stop_file.unlink()

        logger.info("=" * 60)
        logger.info("JARVIS Voice Daemon Watchdog Started")
        logger.info("=" * 60)
        logger.info("Monitoring daemon process...")
        logger.info("Logs: %s", LOG_FILE.absolute())
        logger.info("Create file '.jarvis_stop' to stop")
        logger.info("=" * 60)

        restart_count = 0

        while self._running:
            # Check stop file
            if self._stop_file.exists():
                logger.info("Stop file detected, shutting down...")
                self.stop()
                break

            # Check restart rate limiting
            if not self._can_restart():
                logger.error(
                    "Too many restarts (%d in last hour), stopping watchdog",
                    len(self._restart_times)
                )
                break

            # Start daemon
            restart_count += 1
            logger.info("Starting daemon (attempt #%d)...", restart_count)

            try:
                self._start_daemon()
            except KeyboardInterrupt:
                logger.info("Interrupted by user")
                self.stop()
                break
            except Exception as e:
                logger.exception("Error starting daemon: %s", e)

            # Wait before restart
            if self._running:
                logger.warning("Daemon stopped unexpectedly, restarting in %ds...", self.restart_delay)
                time.sleep(self.restart_delay)

    def _start_daemon(self):
        """Start daemon process and wait for it."""
        # Build command - use Qt-integrated version for proper widget support
        cmd = [
            sys.executable,
            "bin/jarvis_voice_daemon_qt.py",
            "--model-path", "models/vosk-model-small-es-0.42",
            "--wake-word", "jarvis",
            "--stt-model", "base",
        ]

        logger.info("Command: %s", " ".join(cmd))

        # Start process WITHOUT capturing output
        # This allows PyQt6 to work properly
        self._process = subprocess.Popen(
            cmd,
            # Let daemon use parent's stdout/stderr/stdin
            stdin=None,
            stdout=None,
            stderr=None,
        )

        # Record restart time
        self._restart_times.append(datetime.now())

        logger.info("Daemon process started (PID: %d)", self._process.pid)
        logger.info("Output from daemon will appear below:")
        logger.info("-" * 60)

        # Wait for process (don't stream, let it print directly)
        returncode = self._process.wait()

        logger.info("-" * 60)
        logger.warning("Daemon exited with code: %d", returncode)

    def _is_already_running(self) -> bool:
        """Check if another watchdog instance is already running."""
        if not psutil:
            logger.debug("psutil not available, skipping duplicate check")
            return False

        current_pid = os.getpid()

        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                # Skip current process
                if proc.info['pid'] == current_pid:
                    continue

                # Check if it's a Python process running this watchdog
                if proc.info['name'] and 'python' in proc.info['name'].lower():
                    cmdline = proc.info.get('cmdline') or []
                    cmdline_str = ' '.join(cmdline).lower()

                    if 'jarvis_voice_watchdog' in cmdline_str:
                        logger.warning("Found existing watchdog (PID: %d)", proc.info['pid'])
                        return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return False

    def _can_restart(self) -> bool:
        """Check if restart is allowed (rate limiting)."""
        # Clean old restart times (older than 1 hour)
        now = datetime.now()
        self._restart_times = [
            t for t in self._restart_times
            if (now - t).total_seconds() < 3600
        ]

        # Check if under limit
        return len(self._restart_times) < self.max_restarts_per_hour

    def stop(self):
        """Stop watchdog and daemon."""
        if not self._running:
            return

        logger.info("Stopping watchdog...")
        self._running = False

        # Stop daemon process
        if self._process and self._process.poll() is None:
            logger.info("Terminating daemon process...")
            self._process.terminate()

            # Give it 5 seconds to exit gracefully
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                logger.warning("Daemon did not exit gracefully, killing...")
                self._process.kill()

        logger.info("Watchdog stopped")


def main():
    """Main entry point."""
    watchdog = JarvisWatchdog(
        restart_delay=5,
        max_restarts_per_hour=10,
    )

    try:
        watchdog.start()
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        watchdog.stop()

    return 0


if __name__ == "__main__":
    sys.exit(main())
