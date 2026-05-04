"""LLM client with multiple provider support."""
import hashlib
import json
from pathlib import Path


class LLMClient:
    """Unified LLM client with caching."""

    def __init__(self, provider: str = "openai", model: str = "gpt-4",
                 api_key: str | None = None, cache_dir: str = "cache"):
        """
        Initialize LLM client.

        Args:
            provider: 'openai', 'anthropic', or 'ollama'
            model: Model name
            api_key: API key (not needed for ollama)
            cache_dir: Directory for response caching
        """
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)

        self.client = self._init_client()

    def _init_client(self):
        """Initialize provider-specific client."""
        if self.provider == "openai":
            try:
                from openai import OpenAI
                return OpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError("OpenAI package not installed. Run: pip install openai")

        elif self.provider == "anthropic":
            try:
                from anthropic import Anthropic
                return Anthropic(api_key=self.api_key)
            except ImportError:
                raise ImportError("Anthropic package not installed. Run: pip install anthropic")

        elif self.provider == "ollama":
            # Lightweight implementation without extra dependency
            return None  # We'll use requests directly

        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

    def generate(self, messages: list[dict], temperature: float = 0.0,
                 max_tokens: int = 500, use_cache: bool = True) -> dict:
        """
        Generate response with optional caching.

        Returns:
            {
                "response": str,
                "tokens_used": int,
                "cached": bool
            }
        """
        # Check cache
        if use_cache:
            cache_key = self._get_cache_key(messages, temperature, max_tokens)
            cached = self._get_from_cache(cache_key)
            if cached:
                cached["cached"] = True
                return cached

        # Generate response
        if self.provider == "openai":
            result = self._generate_openai(messages, temperature, max_tokens)
        elif self.provider == "anthropic":
            result = self._generate_anthropic(messages, temperature, max_tokens)
        elif self.provider == "ollama":
            result = self._generate_ollama(messages, temperature, max_tokens)
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        result["cached"] = False

        # Cache result
        if use_cache:
            self._save_to_cache(cache_key, result)

        return result

    def _generate_openai(self, messages: list[dict], temperature: float,
                        max_tokens: int) -> dict:
        """Generate with OpenAI API."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )

        return {
            "response": response.choices[0].message.content,
            "tokens_used": response.usage.total_tokens
        }

    def _generate_anthropic(self, messages: list[dict], temperature: float,
                           max_tokens: int) -> dict:
        """Generate with Anthropic API."""
        # Extract system message
        system = ""
        user_messages = []

        for msg in messages:
            if msg["role"] == "system":
                system = msg["content"]
            else:
                user_messages.append(msg)

        response = self.client.messages.create(
            model=self.model,
            system=system,
            messages=user_messages,
            temperature=temperature,
            max_tokens=max_tokens
        )

        return {
            "response": response.content[0].text,
            "tokens_used": response.usage.input_tokens + response.usage.output_tokens
        }

    def _generate_ollama(self, messages: list[dict], temperature: float,
                        max_tokens: int) -> dict:
        """Generate with Ollama (local)."""
        import requests

        # Convert messages to Ollama format
        prompt = "\n\n".join([f"{m['role']}: {m['content']}" for m in messages])

        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": self.model,
                "prompt": prompt,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            },
            timeout=120,
        )

        if response.status_code != 200:
            raise Exception(f"Ollama error: {response.text}")

        data = response.json()
        return {
            "response": data["response"],
            "tokens_used": data.get("eval_count", 0) + data.get("prompt_eval_count", 0)
        }

    def _get_cache_key(self, messages: list[dict], temperature: float,
                      max_tokens: int) -> str:
        """Generate cache key from request parameters."""
        cache_input = {
            "provider": self.provider,
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        serialized = json.dumps(cache_input, sort_keys=True)
        return hashlib.sha256(serialized.encode()).hexdigest()

    def _get_from_cache(self, key: str) -> dict | None:
        """Retrieve from cache."""
        cache_file = self.cache_dir / f"{key}.json"
        if cache_file.exists():
            with open(cache_file, encoding="utf-8") as f:
                return json.load(f)
        return None

    def _save_to_cache(self, key: str, data: dict):
        """Save to cache."""
        cache_file = self.cache_dir / f"{key}.json"
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
