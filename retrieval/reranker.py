"""Cross-encoder reranker for improved retrieval precision.

Default model: bge-reranker-v2-m3 (multilingual ES+EN, Apache 2.0).
Fallback:      ms-marco-MiniLM-L-6-v2 (English only, lighter).
"""
import logging

try:
    from sentence_transformers import CrossEncoder
except ImportError:
    CrossEncoder = None  # type: ignore[assignment,misc]

logger = logging.getLogger(__name__)

# Preset aliases
RERANKER_MODELS = {
    "multilingual": "BAAI/bge-reranker-v2-m3",          # ES+EN, recommended
    "default":      "cross-encoder/ms-marco-MiniLM-L-6-v2",  # EN only, lightweight
}


class Reranker:
    """Cross-encoder reranker for retrieved chunks."""

    def __init__(self, model_name: str = "multilingual"):
        """
        Args:
            model_name: Alias ("multilingual", "default") or a HuggingFace model ID.
        """
        if CrossEncoder is None:
            raise ImportError(
                "sentence-transformers required for Reranker. "
                "pip install sentence-transformers"
            )
        model_id = RERANKER_MODELS.get(model_name, model_name)
        self.model = CrossEncoder(model_id)
        logger.info(f"Reranker loaded: {model_id}")

    def rerank(
        self,
        query: str,
        chunks: list[tuple[dict, float]],
        top_k: int = 5,
    ) -> list[tuple[dict, float]]:
        """Rerank retrieved chunks using cross-encoder scores.

        Args:
            query:  Original query text.
            chunks: List of (chunk_dict, retrieval_score) from vector search.
            top_k:  Number of results to return.

        Returns:
            top_k chunks sorted by cross-encoder score (descending).
        """
        if not chunks:
            return []

        pairs = [(query, chunk.get("content", chunk.get("text", ""))) for chunk, _ in chunks]
        scores = self.model.predict(pairs)

        reranked = sorted(zip([c for c, _ in chunks], scores), key=lambda x: x[1], reverse=True)
        return [(chunk, float(score)) for chunk, score in reranked[:top_k]]
