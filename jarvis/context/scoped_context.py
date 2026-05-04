"""Scoped Context Manager - Separa contextos por ámbito de operación.

Evita mezcla de contextos entre diferentes tipos de operaciones:
- NAVIGATION: Búsqueda de carpetas/archivos
- GIT: Operaciones git (commit, pull, push)
- APPLICATION: Apps/webs abiertas
- RAG: Búsquedas de documentos
"""

import logging
from enum import Enum
from typing import Any

from ..conversation_context import ConversationContextManager, ConversationEntity

logger = logging.getLogger(__name__)


class ContextScope(Enum):
    """Ámbitos de contexto separados."""
    NAVIGATION = "navigation"     # Búsquedas de carpetas/archivos
    GIT = "git"                   # Operaciones git
    APPLICATION = "application"   # Apps/webs abiertas
    RAG = "rag"                   # Documentos y búsquedas RAG
    SYSTEM = "system"             # Operaciones de sistema


class ScopedContextManager:
    """Gestiona contextos separados por ámbito de operación.

    Cada scope tiene su propio ConversationContextManager independiente.
    Esto evita que entidades de diferentes ámbitos se confundan.

    Ejemplo:
        >>> scoped = ScopedContextManager()
        >>> # Navegación: Usuario busca carpeta "rag"
        >>> scoped.update_entity(ContextScope.NAVIGATION, "rag", "directory", {"path": "C:/Proyectos/RAG"})
        >>> # Git: Usuario hace commit (no se confunde con navegación)
        >>> scoped.update_entity(ContextScope.GIT, "rag", "repository", {"last_commit": "abc123"})
        >>> # Obtener entidad específica de cada scope
        >>> nav_rag = scoped.get_entity(ContextScope.NAVIGATION, "rag")  # carpeta
        >>> git_rag = scoped.get_entity(ContextScope.GIT, "rag")         # repo
    """

    def __init__(self, decay_minutes: int = 5):
        """Initialize scoped context manager.

        Args:
            decay_minutes: Minutes before entities decay in each scope
        """
        self.decay_minutes = decay_minutes

        # Create separate context manager for each scope
        self.scopes: dict[ContextScope, ConversationContextManager] = {
            scope: ConversationContextManager(decay_minutes=decay_minutes)
            for scope in ContextScope
        }

        logger.info(f"ScopedContextManager initialized with {len(self.scopes)} scopes")

    def update_entity(
        self,
        scope: ContextScope,
        name: str,
        entity_type: str,
        metadata: dict[str, Any] | None = None
    ):
        """Update entity in specific scope.

        Args:
            scope: Context scope (NAVIGATION, GIT, APPLICATION, etc.)
            name: Entity name
            entity_type: Type of entity (directory, file, app, repository, etc.)
            metadata: Additional metadata
        """
        self.scopes[scope].update_entity(name, entity_type, metadata)
        logger.debug(f"Updated entity '{name}' in scope {scope.value}")

    def get_entity(self, scope: ContextScope, name: str) -> ConversationEntity | None:
        """Get entity from specific scope.

        Args:
            scope: Context scope
            name: Entity name

        Returns:
            ConversationEntity if found, None otherwise
        """
        # Entities are stored lowercase in conversation_context
        name_lower = name.lower()
        return self.scopes[scope].entities.get(name_lower)

    def get_most_recent_entity(self, scope: ContextScope) -> ConversationEntity | None:
        """Get most recently mentioned entity in scope.

        Args:
            scope: Context scope

        Returns:
            Most recent entity or None
        """
        scope_entities = self.scopes[scope].entities
        if not scope_entities:
            return None

        # Sort by last_mentioned (most recent first)
        sorted_entities = sorted(
            scope_entities.values(),
            key=lambda e: e.last_mentioned,
            reverse=True
        )

        return sorted_entities[0] if sorted_entities else None

    def is_followup_query(self, query: str, scope: ContextScope | None = None) -> bool:
        """Check if query is a follow-up in specific scope.

        Args:
            query: User query
            scope: Specific scope to check (or None for all scopes)

        Returns:
            True if follow-up query detected
        """
        if scope:
            return self.scopes[scope].is_followup_query(query)

        # Check all scopes
        return any(
            ctx.is_followup_query(query)
            for ctx in self.scopes.values()
        )

    def get_followup_entity(
        self,
        query: str,
        scope: ContextScope | None = None
    ) -> ConversationEntity | None:
        """Get entity for follow-up query.

        Args:
            query: User query
            scope: Specific scope to check (or None to check all)

        Returns:
            Entity if follow-up detected, None otherwise
        """
        if scope:
            return self.scopes[scope].get_followup_entity(query)

        # Check all scopes (prioritize most recent across all scopes)
        all_followups = []
        for ctx in self.scopes.values():
            entity = ctx.get_followup_entity(query)
            if entity:
                all_followups.append(entity)

        if not all_followups:
            return None

        # Return most recently mentioned
        return max(all_followups, key=lambda e: e.last_mentioned)

    def clear_scope(self, scope: ContextScope):
        """Clear all entities in specific scope.

        Args:
            scope: Scope to clear
        """
        self.scopes[scope].entities.clear()
        self.scopes[scope].current_topic = None
        logger.info(f"Cleared scope: {scope.value}")

    def clear_all(self):
        """Clear all scopes."""
        for scope in self.scopes:
            self.clear_scope(scope)
        logger.info("Cleared all scopes")

    def get_stats(self) -> dict[str, Any]:
        """Get statistics about all scopes.

        Returns:
            Dict with stats per scope
        """
        stats = {}
        for scope, ctx in self.scopes.items():
            stats[scope.value] = {
                "entity_count": len(ctx.entities),
                "current_topic": ctx.current_topic,
                "last_action": ctx.last_action
            }

        return stats
