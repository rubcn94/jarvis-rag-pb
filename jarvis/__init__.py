"""Jarvis - Local AI Assistant with Voice, RAG, and System Automation."""

__version__ = "1.0.0"
__author__ = "Ruben"

from .config import JarvisConfig

try:
    from .orchestrator import JarvisOrchestrator
except Exception:  # noqa: BLE001
    JarvisOrchestrator = None  # type: ignore[assignment,misc]

__all__ = ["JarvisOrchestrator", "JarvisConfig"]
