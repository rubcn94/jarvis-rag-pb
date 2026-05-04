"""LLMRouter — provider selection with fallback chain.

Usage::

    router = LLMRouter([
        OllamaProvider(),           # local first
        AnthropicProvider(),        # cloud fallback
        OpenAIProvider(),           # second cloud fallback
    ])
    response = await router.generate(messages)

The router tries providers in order, skipping unavailable ones and catching
network/auth errors.  Each failed attempt is logged at WARNING level.
"""
from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator

from jarvis.llm.base import LLMConfig, LLMProvider, LLMResponse, Message

logger = logging.getLogger(__name__)


class LLMRouter:
    """Try providers in priority order; fall back on failure.

    Args:
        providers: Ordered list — first available and non-failing wins.
        default_config: Config applied when callers don't pass one.
    """

    def __init__(
        self,
        providers: list[LLMProvider],
        default_config: LLMConfig | None = None,
    ):
        self._providers = providers
        self._config = default_config or LLMConfig()

    # ------------------------------------------------------------------
    # Factory helpers
    # ------------------------------------------------------------------

    @classmethod
    def default(cls) -> LLMRouter:
        """Build a sensible default router: Ollama → Anthropic → OpenAI."""
        from jarvis.llm.providers.anthropic_provider import AnthropicProvider
        from jarvis.llm.providers.ollama_provider import OllamaProvider
        from jarvis.llm.providers.openai_provider import OpenAIProvider

        return cls([
            OllamaProvider(),
            AnthropicProvider(),
            OpenAIProvider(),
        ])

    @classmethod
    def from_env(cls) -> LLMRouter:
        """Build router guided by JARVIS_LLM_PROVIDER env var.

        JARVIS_LLM_PROVIDER=ollama      → only Ollama
        JARVIS_LLM_PROVIDER=anthropic   → only Anthropic
        JARVIS_LLM_PROVIDER=openai      → only OpenAI
        JARVIS_LLM_PROVIDER=groq        → only Groq
        (unset)                         → default priority chain
        """
        provider_name = os.getenv("JARVIS_LLM_PROVIDER", "").lower()

        from jarvis.llm.providers.anthropic_provider import AnthropicProvider
        from jarvis.llm.providers.groq_provider import GroqProvider
        from jarvis.llm.providers.ollama_provider import OllamaProvider
        from jarvis.llm.providers.openai_provider import OpenAIProvider

        _MAP = {
            "anthropic": AnthropicProvider,
            "openai":    OpenAIProvider,
            "ollama":    OllamaProvider,
            "groq":      GroqProvider,
        }

        if provider_name in _MAP:
            return cls([_MAP[provider_name]()])

        return cls.default()

    # ------------------------------------------------------------------
    # Core API
    # ------------------------------------------------------------------

    async def generate(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        """Generate a response, trying each provider in order."""
        cfg = config or self._config
        last_exc: Exception | None = None

        for provider in self._providers:
            if not provider.is_available():
                logger.debug("Skipping unavailable provider: %s", provider.name)
                continue
            try:
                return await provider.generate(messages, cfg)
            except Exception as exc:
                logger.warning("Provider %r failed: %s", provider.name, exc)
                last_exc = exc

        raise RuntimeError(
            f"All LLM providers failed. Last error: {last_exc}"
        ) from last_exc

    async def stream(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[str]:
        """Stream tokens, trying each provider in order."""
        cfg = config or self._config

        for provider in self._providers:
            if not provider.is_available():
                continue
            try:
                async for token in provider.stream(messages, cfg):
                    yield token
                return
            except Exception as exc:
                logger.warning("Provider %r stream failed: %s", provider.name, exc)

        raise RuntimeError("All LLM providers failed during streaming")

    def available_providers(self) -> list[str]:
        """Names of providers that report themselves as available."""
        return [p.name for p in self._providers if p.is_available()]

    def count_tokens(self, text: str) -> int:
        """Estimate tokens using the first available provider."""
        for p in self._providers:
            if p.is_available():
                return p.count_tokens(text)
        return max(1, len(text) // 4)
