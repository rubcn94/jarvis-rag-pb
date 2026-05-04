"""Ollama local LLM provider (offline-first).

Calls the Ollama REST API running at localhost:11434.
Models: qwen3.5:9b, qwen2.5-coder:32b, llama3.3:70b, etc.
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator

import httpx

from jarvis.llm.base import LLMConfig, LLMProvider, LLMResponse, Message

logger = logging.getLogger(__name__)

_DEFAULT_MODEL = "qwen3.5:9b"
_DEFAULT_BASE_URL = "http://localhost:11434"


class OllamaProvider(LLMProvider):
    """Local LLM via Ollama REST API."""

    name = "ollama"

    def __init__(
        self,
        config: LLMConfig | None = None,
        base_url: str = _DEFAULT_BASE_URL,
    ):
        self._config = config or LLMConfig(model=_DEFAULT_MODEL)
        self._base_url = base_url.rstrip("/")
        self._http: httpx.AsyncClient | None = None

    def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._config.timeout,
            )
        return self._http

    def is_available(self) -> bool:
        try:
            resp = httpx.get(f"{self._base_url}/api/tags", timeout=2)
            return resp.status_code == 200
        except Exception:
            return False

    def count_tokens(self, text: str) -> int:
        return max(1, len(text) // 4)

    def _build_messages(self, messages: list[Message]) -> list[dict]:
        return [{"role": m.role, "content": m.content} for m in messages]

    async def generate(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        cfg = config or self._config
        model = cfg.model if cfg.model != "default" else _DEFAULT_MODEL
        t0 = time.monotonic()

        resp = await self._client().post(
            "/api/chat",
            json={
                "model": model,
                "messages": self._build_messages(messages),
                "stream": False,
                "options": {"temperature": cfg.temperature, "num_predict": cfg.max_tokens},
            },
        )
        resp.raise_for_status()
        data = resp.json()

        return LLMResponse(
            content=data["message"]["content"],
            model=model,
            provider=self.name,
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
            latency_ms=(time.monotonic() - t0) * 1000,
        )

    async def stream(
        self,
        messages: list[Message],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[str]:
        cfg = config or self._config
        model = cfg.model if cfg.model != "default" else _DEFAULT_MODEL

        async with self._client().stream(
            "POST",
            "/api/chat",
            json={
                "model": model,
                "messages": self._build_messages(messages),
                "stream": True,
                "options": {"temperature": cfg.temperature, "num_predict": cfg.max_tokens},
            },
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        yield token
                except json.JSONDecodeError:
                    continue
