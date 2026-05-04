"""OpenAI LLM provider."""
from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator

from jarvis.llm.base import LLMConfig, LLMProvider, LLMResponse, Message

logger = logging.getLogger(__name__)

try:
    import openai as _openai
    _AVAILABLE = True
except ImportError:
    _openai = None  # type: ignore[assignment]
    _AVAILABLE = False

_DEFAULT_MODEL = "gpt-4o-mini"


class OpenAIProvider(LLMProvider):
    """GPT via OpenAI API."""

    name = "openai"

    def __init__(self, config: LLMConfig | None = None, api_key: str | None = None):
        self._config = config or LLMConfig(model=_DEFAULT_MODEL)
        self._api_key = api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not _AVAILABLE:
                raise ImportError("openai SDK required: pip install openai")
            kwargs = {}
            if self._api_key:
                kwargs["api_key"] = self._api_key
            self._client = _openai.AsyncOpenAI(**kwargs)
        return self._client

    def is_available(self) -> bool:
        return _AVAILABLE

    def count_tokens(self, text: str) -> int:
        try:
            import tiktoken
            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            return max(1, len(text) // 4)

    async def generate(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        cfg = config or self._config
        client = self._get_client()

        oai_msgs = [{"role": m.role, "content": m.content} for m in messages]
        t0 = time.monotonic()

        resp = await client.chat.completions.create(
            model=cfg.model if cfg.model != "default" else _DEFAULT_MODEL,
            max_tokens=cfg.max_tokens,
            temperature=cfg.temperature,
            messages=oai_msgs,
        )
        usage = resp.usage

        return LLMResponse(
            content=resp.choices[0].message.content or "",
            model=resp.model,
            provider=self.name,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            latency_ms=(time.monotonic() - t0) * 1000,
        )

    async def stream(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[str]:
        cfg = config or self._config
        client = self._get_client()

        oai_msgs = [{"role": m.role, "content": m.content} for m in messages]

        async with client.chat.completions.stream(
            model=cfg.model if cfg.model != "default" else _DEFAULT_MODEL,
            max_tokens=cfg.max_tokens,
            messages=oai_msgs,
        ) as stream_ctx:
            async for chunk in stream_ctx:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield delta
