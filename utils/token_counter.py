"""Token counting utilities with tiktoken."""

import tiktoken


class TokenCounter:
    """Efficient token counting for various models."""

    def __init__(self, model: str = "gpt-4"):
        """Initialize with model-specific encoding."""
        try:
            self.encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            # Fallback to cl100k_base (GPT-4, Claude approximation)
            self.encoding = tiktoken.get_encoding("cl100k_base")

    def count(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.encoding.encode(text))

    def count_messages(self, messages: list[dict]) -> int:
        """Count tokens in message list (chat format)."""
        total = 0
        for msg in messages:
            # Account for message formatting overhead
            total += 4  # <|start|>role<|end|>\n
            total += self.count(msg.get("content", ""))
        total += 2  # <|start|>assistant<|end|>
        return total

    def truncate(self, text: str, max_tokens: int) -> str:
        """Truncate text to max_tokens."""
        tokens = self.encoding.encode(text)
        if len(tokens) <= max_tokens:
            return text
        return self.encoding.decode(tokens[:max_tokens])

    def split_by_tokens(self, text: str, chunk_size: int, overlap: int = 0) -> list[str]:
        """Split text into chunks by token count."""
        tokens = self.encoding.encode(text)
        chunks = []

        start = 0
        while start < len(tokens):
            end = start + chunk_size
            chunk_tokens = tokens[start:end]
            chunks.append(self.encoding.decode(chunk_tokens))
            start = end - overlap

        return chunks
