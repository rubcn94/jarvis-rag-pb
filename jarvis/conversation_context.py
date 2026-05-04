"""Conversation context manager for JARVIS.

Tracks conversational entities and topics to understand if user is:
- Continuing previous topic
- Changing to new topic
- Asking follow-up questions
"""
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class ConversationEntity:
    """Represents an entity mentioned in conversation."""
    name: str  # Entity name (e.g., "rag", "youtube", "netflix")
    entity_type: str  # Type: directory, application, website, file
    mentions: int  # Number of times mentioned
    last_mentioned: datetime  # Last time mentioned
    metadata: dict[str, Any]  # Additional info (path, URL, etc.)


class ConversationContextManager:
    """Manages conversation context and entity tracking."""

    def __init__(self, decay_minutes: int = 5):
        """Initialize context manager.

        Args:
            decay_minutes: Minutes before context is considered stale
        """
        self.decay_minutes = decay_minutes
        self.entities: dict[str, ConversationEntity] = {}
        self.current_topic: str | None = None
        self.last_action: str | None = None  # Last action performed

    def update_entity(
        self,
        name: str,
        entity_type: str,
        metadata: dict[str, Any] | None = None
    ):
        """Update or add an entity to context.

        Args:
            name: Entity name
            entity_type: Entity type (directory, app, website, file)
            metadata: Additional metadata
        """
        name_lower = name.lower()

        if name_lower in self.entities:
            # Update existing entity
            entity = self.entities[name_lower]
            entity.mentions += 1
            entity.last_mentioned = datetime.now()
            if metadata:
                entity.metadata.update(metadata)
        else:
            # Create new entity
            self.entities[name_lower] = ConversationEntity(
                name=name,
                entity_type=entity_type,
                mentions=1,
                last_mentioned=datetime.now(),
                metadata=metadata or {}
            )

        # Update current topic
        self.current_topic = name_lower
        logger.debug(f"Updated entity context: {name} ({entity_type})")

    def get_entity(self, name: str) -> ConversationEntity | None:
        """Get entity by name.

        Args:
            name: Entity name

        Returns:
            ConversationEntity if found and not stale, None otherwise
        """
        name_lower = name.lower()
        entity = self.entities.get(name_lower)

        if entity:
            # Check if stale
            age = datetime.now() - entity.last_mentioned
            if age > timedelta(minutes=self.decay_minutes):
                logger.debug(f"Entity {name} is stale, ignoring")
                return None

        return entity

    def get_recent_entity(self) -> ConversationEntity | None:
        """Get most recently mentioned entity (if not stale).

        Returns:
            Most recent ConversationEntity or None
        """
        if not self.entities:
            return None

        # Find most recent non-stale entity
        recent_entities = [
            entity for entity in self.entities.values()
            if (datetime.now() - entity.last_mentioned) <= timedelta(minutes=self.decay_minutes)
        ]

        if not recent_entities:
            return None

        # Return most recently mentioned
        return max(recent_entities, key=lambda e: e.last_mentioned)

    def is_followup_query(self, query: str) -> bool:
        """Check if query is a follow-up to previous topic.

        Args:
            query: Current query

        Returns:
            True if this appears to be a follow-up query
        """
        query_lower = query.lower()

        # Check for follow-up indicators
        followup_indicators = [
            "abrelo", "ábrelo", "abrela", "open it",
            "muéstramelo", "muestramelo", "show it",
            "dónde está", "donde esta", "where is it",
            "y abrelo", "i abrelo",  # "y" instead of "y" is common typo
            "el directorio exacto", "la ruta exacta",
            "dame el directorio", "dame la ruta",
        ]

        if any(indicator in query_lower for indicator in followup_indicators):
            # Check if we have recent context
            recent_entity = self.get_recent_entity()
            if recent_entity:
                logger.info(f"Detected follow-up query about: {recent_entity.name}")
                return True

        return False

    def get_followup_entity(self, query: str) -> ConversationEntity | None:
        """Get entity that query is following up on.

        Args:
            query: Current query

        Returns:
            ConversationEntity if this is a follow-up, None otherwise
        """
        if self.is_followup_query(query):
            return self.get_recent_entity()
        return None

    def set_last_action(self, action: str):
        """Record last action performed.

        Args:
            action: Action performed (e.g., "opened_directory", "searched_directory")
        """
        self.last_action = action
        logger.debug(f"Set last action: {action}")

    def clear_context(self):
        """Clear conversation context."""
        self.entities.clear()
        self.current_topic = None
        self.last_action = None
        logger.info("Cleared conversation context")

    def get_stats(self) -> dict[str, Any]:
        """Get context statistics.

        Returns:
            Statistics dict
        """
        recent_entities = [
            entity for entity in self.entities.values()
            if (datetime.now() - entity.last_mentioned) <= timedelta(minutes=self.decay_minutes)
        ]

        return {
            "total_entities": len(self.entities),
            "recent_entities": len(recent_entities),
            "current_topic": self.current_topic,
            "last_action": self.last_action,
            "decay_minutes": self.decay_minutes
        }
