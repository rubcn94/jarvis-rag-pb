"""Groq LLM provider — fastest inference for open models.

Models: llama-3.3-70b-versatile, mixtral-8x7b-32768, gemma2-9b-it.
Groq uses an OpenAI-compatible API.
"""
from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator

from jarvis.llm.base import LLMConfig, LLMProvider, LLMResponse, Message

logger = logging.getLogger(__name__)

try:
    from groq import AsyncGroq as _AsyncGroq
    _AVAILABLE = True
except ImportError:
    _AsyncGroq = None  # type: ignore[assignment,misc]
    _AVAILABLE = False

_DEFAULT_MODEL = "llama-3.3-70b-versatile"


class GroqProvider(LLMProvider):
    """Ultra-fast inference via Groq API (OpenAI-compatible)."""

    name = "groq"

    def __init__(self, config: LLMConfig | None = None, api_key: str | None = None):
        self._config = config or LLMConfig(model=_DEFAULT_MODEL)
        self._api_key = api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not _AVAILABLE:
                raise ImportError("groq SDK required: pip install groq")
            kwargs = {}
            if self._api_key:
                kwargs["api_key"] = self._api_key
            self._client = _AsyncGroq(**kwargs)
        return self._client

    def is_available(self) -> bool:
        return _AVAILABLE

    def count_tokens(self, text: str) -> int:
        return max(1, len(text) // 4)

    async def generate(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        cfg = config or self._config
        client = self._get_client()
        model = cfg.model if cfg.model != "default" else _DEFAULT_MODEL

        groq_msgs = [{"role": m.role, "content": m.content} for m in messages]
        t0 = time.monotonic()

        resp = await client.chat.completions.create(
            model=model,
            max_tokens=cfg.max_tokens,
            temperature=cfg.temperature,
            messages=groq_msgs,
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
        model = cfg.model if cfg.model != "default" else _DEFAULT_MODEL

        groq_msgs = [{"role": m.role, "content": m.content} for m in messages]

        async with client.chat.completions.with_streaming_response.create(
            model=model,
            max_tokens=cfg.max_tokens,
            messages=groq_msgs,
            stream=True,
        ) as resp:
            async for chunk in resp.iter_lines():
                if chunk.startswith("data: ") and not chunk.endswith("[DONE]"):
                    import json
                    try:
                        data = json.loads(chunk[6:])
                        token = data["choices"][0]["delta"].get("content", "")
                        if token:
                            yield token
                    except Exception:
                        continue
