"""Discovery module - Auto-detects applications and paths on the system."""

from .app_registry import ApplicationRegistry
from .path_indexer import PathIndexer

__all__ = ['ApplicationRegistry', 'PathIndexer']
