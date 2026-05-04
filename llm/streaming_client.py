"""Streaming LLM client for real-time responses."""

import json
import logging
from collections.abc import Iterator

logger = logging.getLogger(__name__)


class StreamingLLMClient:
    """LLM client with streaming support for real-time token generation."""

    def __init__(
        self,
        provider: str = "ollama",
        model: str = "llama3.2:3b",
        api_key: str | None = None,
        base_url: str | None = None
    ):
        """
        Initialize streaming LLM client.

        Args:
            provider: LLM provider (ollama, openai, anthropic)
            model: Model name
            api_key: API key for cloud providers
            base_url: Base URL for API
        """
        self.provider = provider.lower()
        self.model = model
        self.api_key = api_key
        self.base_url = base_url or self._get_default_base_url()

    def _get_default_base_url(self) -> str:
        """Get default base URL for provider."""
        if self.provider == "ollama":
            return "http://localhost:11434"
        elif self.provider == "openai":
            return "https://api.openai.com/v1"
        elif self.provider == "anthropic":
            return "https://api.anthropic.com/v1"
        return ""

    def stream(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000
    ) -> Iterator[str]:
        """
        Stream LLM response token by token.

        Args:
            prompt: User prompt
            system_prompt: System prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Yields:
            Token strings as they're generated
        """
        if self.provider == "ollama":
            yield from self._stream_ollama(prompt, system_prompt, temperature, max_tokens)
        elif self.provider == "openai":
            yield from self._stream_openai(prompt, system_prompt, temperature, max_tokens)
        elif self.provider == "anthropic":
            yield from self._stream_anthropic(prompt, system_prompt, temperature, max_tokens)
        else:
            raise ValueError(f"Unsupported provider for streaming: {self.provider}")

    def _stream_ollama(
        self,
        prompt: str,
        system_prompt: str | None,
        temperature: float,
        max_tokens: int
    ) -> Iterator[str]:
        """Stream from Ollama."""
        try:
            import requests

            url = f"{self.base_url}/api/generate"
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": True,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens
                }
            }

            if system_prompt:
                payload["system"] = system_prompt

            response = requests.post(url, json=payload, stream=True, timeout=60)
            response.raise_for_status()

            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        if 'response' in data:
                            yield data['response']
                        if data.get('done', False):
                            break
                    except json.JSONDecodeError:
                        continue

        except Exception as e:
            logger.error(f"Ollama streaming failed: {e}")
            raise

    def _stream_openai(
        self,
        prompt: str,
        system_prompt: str | None,
        temperature: float,
        max_tokens: int
    ) -> Iterator[str]:
        """Stream from OpenAI."""
        try:
            import openai

            if not self.api_key:
                raise ValueError("OpenAI API key required")

            client = openai.OpenAI(api_key=self.api_key)

            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            stream = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True
            )

            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            logger.error(f"OpenAI streaming failed: {e}")
            raise

    def _stream_anthropic(
        self,
        prompt: str,
        system_prompt: str | None,
        temperature: float,
        max_tokens: int
    ) -> Iterator[str]:
        """Stream from Anthropic."""
        try:
            import anthropic

            if not self.api_key:
                raise ValueError("Anthropic API key required")

            client = anthropic.Anthropic(api_key=self.api_key)

            with client.messages.stream(
                model=self.model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt or "",
                messages=[{"role": "user", "content": prompt}]
            ) as stream:
                for text in stream.text_stream:
                    yield text

        except Exception as e:
            logger.error(f"Anthropic streaming failed: {e}")
            raise


class StreamCollector:
    """Utility to collect streaming tokens."""

    def __init__(self):
        """Initialize collector."""
        self.tokens = []
        self.full_text = ""

    def add_token(self, token: str):
        """Add a token."""
        self.tokens.append(token)
        self.full_text += token

    def get_text(self) -> str:
        """Get full collected text."""
        return self.full_text

    def get_tokens(self) -> list:
        """Get list of tokens."""
        return self.tokens

    def clear(self):
        """Clear collected data."""
        self.tokens = []
        self.full_text = ""


def stream_with_callback(
    streaming_client: StreamingLLMClient,
    prompt: str,
    callback: callable,
    **kwargs
) -> str:
    """
    Stream LLM response with callback for each token.

    Args:
        streaming_client: StreamingLLMClient instance
        prompt: User prompt
        callback: Function called with each token
        **kwargs: Additional arguments for stream()

    Returns:
        Full response text
    """
    collector = StreamCollector()

    for token in streaming_client.stream(prompt, **kwargs):
        collector.add_token(token)
        callback(token)

    return collector.get_text()
