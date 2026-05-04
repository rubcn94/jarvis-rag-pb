"""Anthropic (Claude) LLM provider."""
from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator

from jarvis.llm.base import LLMConfig, LLMProvider, LLMResponse, Message

logger = logging.getLogger(__name__)

try:
    import anthropic as _anthropic
    _AVAILABLE = True
except ImportError:
    _anthropic = None  # type: ignore[assignment]
    _AVAILABLE = False

_DEFAULT_MODEL = "claude-haiku-4-5-20251001"


class AnthropicProvider(LLMProvider):
    """Claude via Anthropic API."""

    name = "anthropic"

    def __init__(self, config: LLMConfig | None = None, api_key: str | None = None):
        self._config = config or LLMConfig(model=_DEFAULT_MODEL)
        self._api_key = api_key  # None → reads ANTHROPIC_API_KEY from env
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not _AVAILABLE:
                raise ImportError("anthropic SDK required: pip install anthropic")
            kwargs = {}
            if self._api_key:
                kwargs["api_key"] = self._api_key
            self._client = _anthropic.Anthropic(**kwargs)
        return self._client

    def is_available(self) -> bool:
        return _AVAILABLE

    def count_tokens(self, text: str) -> int:
        # Rough approximation: 1 token ≈ 4 chars
        return max(1, len(text) // 4)

    async def generate(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        cfg = config or self._config
        client = self._get_client()

        system_parts = [m.content for m in messages if m.role == "system"]
        chat_msgs = [{"role": m.role, "content": m.content} for m in messages if m.role != "system"]

        kwargs: dict = {
            "model": cfg.model if cfg.model != "default" else _DEFAULT_MODEL,
            "max_tokens": cfg.max_tokens,
            "messages": chat_msgs,
        }
        if system_parts:
            kwargs["system"] = "\n\n".join(system_parts)
        if cfg.temperature != 0.7:
            kwargs["temperature"] = cfg.temperature

        t0 = time.monotonic()
        # Anthropic SDK is sync — run in thread via asyncio
        import asyncio
        loop = asyncio.get_event_loop()
        resp = await loop.run_in_executor(None, lambda: client.messages.create(**kwargs))

        return LLMResponse(
            content=resp.content[0].text,
            model=resp.model,
            provider=self.name,
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
            latency_ms=(time.monotonic() - t0) * 1000,
        )

    async def stream(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[str]:
        cfg = config or self._config
        client = self._get_client()

        system_parts = [m.content for m in messages if m.role == "system"]
        chat_msgs = [{"role": m.role, "content": m.content} for m in messages if m.role != "system"]

        kwargs: dict = {
            "model": cfg.model if cfg.model != "default" else _DEFAULT_MODEL,
            "max_tokens": cfg.max_tokens,
            "messages": chat_msgs,
        }
        if system_parts:
            kwargs["system"] = "\n\n".join(system_parts)

        with client.messages.stream(**kwargs) as stream_ctx:
            for text in stream_ctx.text_stream:
                yield text
