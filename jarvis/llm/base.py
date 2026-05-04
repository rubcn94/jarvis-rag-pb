"""LLM Provider Protocol — Phase 4.

Adding a new provider takes ~20 lines: implement generate(), stream(),
count_tokens(), and register in LLMRouter.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Message:
    """Single chat message."""
    role: str   # "system" | "user" | "assistant"
    content: str


@dataclass
class LLMConfig:
    """Shared configuration for any provider."""
    model: str = "default"
    max_tokens: int = 1024
    temperature: float = 0.7
    timeout: float = 30.0
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    """Response from a generate() call."""
    content: str
    model: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0


class LLMProvider(ABC):
    """Abstract base class for LLM providers.

    Implementations: AnthropicProvider, OpenAIProvider, OllamaProvider,
    GroqProvider.

    Example::

        provider = AnthropicProvider(config=LLMConfig(model="claude-haiku-4-5-20251001"))
        response = await provider.generate([Message("user", "hello")])
    """

    name: str = "base"

    @abstractmethod
    async def generate(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        """Generate a complete response."""
        ...

    @abstractmethod
    async def stream(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[str]:
        """Stream response tokens."""
        ...

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Estimate token count for the given text."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the provider can accept requests right now."""
        ...
