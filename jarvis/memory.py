"""Conversational memory system."""
import logging
from collections import deque
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


class ConversationMemory:
    """Manages short-term and long-term memory."""

    def __init__(self, buffer_size: int = 10):
        self.buffer_size = buffer_size
        self.short_term: deque = deque(maxlen=buffer_size)
        self.long_term: list[dict[str, Any]] = []
        self.session_start = datetime.now()

    def add_message(self, role: str, content: str, metadata: dict[str, Any] = None):
        """
        Add message to memory.

        Args:
            role: 'user' or 'assistant'
            content: Message content
            metadata: Optional metadata (action results, tokens used, etc.)
        """
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }

        self.short_term.append(message)

        # Also store in long-term with summary flag
        self.long_term.append(message)

        logger.debug(f"Added {role} message to memory")

    def get_context(self, max_messages: int = None) -> list[dict[str, str]]:
        """
        Get conversation context for LLM.

        Args:
            max_messages: Maximum messages to include (None = all buffer)

        Returns:
            List of messages in format [{"role": "user", "content": "..."}, ...]
        """
        messages = list(self.short_term)
        if max_messages:
            messages = messages[-max_messages:]

        return [
            {"role": msg["role"], "content": msg["content"]}
            for msg in messages
        ]

    def get_summary(self) -> str:
        """Get summary of current conversation."""
        if not self.short_term:
            return "No hay conversación activa."

        user_messages = [m for m in self.short_term if m["role"] == "user"]
        assistant_messages = [m for m in self.short_term if m["role"] == "assistant"]

        summary = f"Sesión iniciada: {self.session_start.strftime('%H:%M:%S')}\n"
        summary += f"Mensajes del usuario: {len(user_messages)}\n"
        summary += f"Respuestas de Jarvis: {len(assistant_messages)}\n"
        summary += f"Total de mensajes en buffer: {len(self.short_term)}"

        return summary

    def clear_short_term(self):
        """Clear short-term memory (keep long-term)."""
        self.short_term.clear()
        logger.info("Short-term memory cleared")

    def clear_all(self):
        """Clear all memory."""
        self.short_term.clear()
        self.long_term.clear()
        self.session_start = datetime.now()
        logger.info("All memory cleared")

    def export_session(self) -> dict[str, Any]:
        """
        Export full session for persistence.

        Returns:
            Session data as dict
        """
        return {
            "session_start": self.session_start.isoformat(),
            "session_end": datetime.now().isoformat(),
            "messages": self.long_term,
            "total_messages": len(self.long_term)
        }
