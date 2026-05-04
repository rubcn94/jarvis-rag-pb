"""Context optimization with deduplication and truncation."""

from utils.token_counter import TokenCounter


class ContextOptimizer:
    """Optimize retrieved context before sending to LLM."""

    def __init__(self, model: str = "gpt-4"):
        self.counter = TokenCounter(model)

    def optimize(self, chunks: list[tuple[dict, float]], max_tokens: int,
                 deduplicate: bool = True) -> tuple[str, dict]:
        """
        Optimize chunks into minimal context.

        Args:
            chunks: List of (chunk_dict, distance) from retrieval
            max_tokens: Strict token budget
            deduplicate: Remove semantically similar chunks

        Returns:
            (optimized_context, stats_dict)
        """
        if not chunks:
            return "", {"chunks_used": 0, "tokens_used": 0, "chunks_dropped": 0}

        # Sort by relevance (lower distance = more similar)
        chunks = sorted(chunks, key=lambda x: x[1])

        # Deduplicate if enabled
        if deduplicate:
            chunks = self._deduplicate(chunks)

        # Build context within budget
        context_parts = []
        tokens_used = 0
        chunks_used = 0
        chunks_dropped = 0

        for chunk, dist in chunks:
            content = chunk.get("content", chunk.get("text", ""))
            chunk_tokens = chunk.get("tokens", self.counter.count(content))

            # Check if adding this chunk exceeds budget
            if tokens_used + chunk_tokens > max_tokens:
                # Try truncating
                remaining = max_tokens - tokens_used
                if remaining > 50:  # Only truncate if we have reasonable space
                    truncated = self.counter.truncate(content, remaining)
                    context_parts.append(truncated)
                    tokens_used += self.counter.count(truncated)
                    chunks_used += 1
                else:
                    chunks_dropped += 1
                break  # Budget exhausted

            context_parts.append(content)
            tokens_used += chunk_tokens
            chunks_used += 1

        # Join with clear separators
        context = "\n\n---\n\n".join(context_parts)

        stats = {
            "chunks_used": chunks_used,
            "tokens_used": tokens_used,
            "chunks_dropped": chunks_dropped,
            "chunks_retrieved": len(chunks)
        }

        return context, stats

    def _deduplicate(self, chunks: list[tuple[dict, float]],
                     similarity_threshold: float = 0.85) -> list[tuple[dict, float]]:
        """
        Remove highly similar chunks.

        Uses simple token overlap ratio. For production, consider
        using embedding similarity.
        """
        if len(chunks) <= 1:
            return chunks

        unique_chunks = [chunks[0]]  # Keep most relevant

        for chunk, dist in chunks[1:]:
            is_duplicate = False
            current_content = chunk.get("content", chunk.get("text", ""))
            current_tokens = set(current_content.lower().split())

            for unique_chunk, _ in unique_chunks:
                unique_content = unique_chunk.get("content", unique_chunk.get("text", ""))
                unique_tokens = set(unique_content.lower().split())

                # Jaccard similarity
                intersection = len(current_tokens & unique_tokens)
                union = len(current_tokens | unique_tokens)

                if union > 0:
                    similarity = intersection / union
                    if similarity > similarity_threshold:
                        is_duplicate = True
                        break

            if not is_duplicate:
                unique_chunks.append((chunk, dist))

        return unique_chunks

    def create_prompt(self, context: str, query: str, system_prompt: str = None) -> list[dict]:
        """
        Create optimized message list for LLM.

        Returns:
            List of message dicts for chat completion
        """
        default_system = (
            "Eres JARVIS, un asistente de inteligencia artificial útil y profesional. "
            "Responde SIEMPRE en español. "
            "Basa tus respuestas ÚNICAMENTE en el contexto proporcionado. "
            "Si el contexto no contiene información relevante, indícalo claramente. "
            "Sé conciso, claro y directo."
        )

        system_msg = system_prompt or default_system

        messages = [
            {"role": "system", "content": system_msg}
        ]

        if context:
            messages.append({
                "role": "user",
                "content": f"Contexto:\n{context}\n\nPregunta: {query}"
            })
        else:
            messages.append({
                "role": "user",
                "content": query
            })

        return messages
