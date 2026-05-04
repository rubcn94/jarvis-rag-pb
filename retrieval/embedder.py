"""Embedding generation with sentence-transformers."""

import hashlib
import numpy as np
from sentence_transformers import SentenceTransformer


class Embedder:
    """Lightweight embedding generator with hash-based caching."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", cache_size: int = 10000):
        """
        Initialize embedder with improved caching.

        Default model: all-MiniLM-L6-v2
        - 22M parameters
        - 384 dimensions
        - Fast inference
        - Good quality/speed tradeoff

        Args:
            model_name: SentenceTransformer model name
            cache_size: Max number of embeddings to cache (default 10000)
        """
        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_embedding_dimension()
        self._cache = {}  # Hash -> embedding mapping
        self._cache_size = cache_size
        self._cache_hits = 0
        self._cache_misses = 0

    def _hash_text(self, text: str) -> str:
        """Generate MD5 hash of text for cache key."""
        return hashlib.md5(text.encode('utf-8')).hexdigest()

    def embed(self, text: str) -> np.ndarray:
        """Generate normalized embedding for single text (with caching)."""
        # Check cache first using hash
        text_hash = self._hash_text(text)
        if text_hash in self._cache:
            self._cache_hits += 1
            return self._cache[text_hash]

        self._cache_misses += 1

        # Generate embedding
        embedding = self.model.encode(text, convert_to_numpy=True)

        # Normalize to unit length for cosine similarity
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm

        # Add to cache (limit size with LRU-like behavior)
        if len(self._cache) >= self._cache_size:
            # Remove oldest 10% when full
            remove_count = max(1, self._cache_size // 10)
            for _ in range(remove_count):
                self._cache.pop(next(iter(self._cache)))

        self._cache[text_hash] = embedding

        return embedding

    def embed_batch(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        """
        Generate normalized embeddings for multiple texts with intelligent caching.

        Args:
            texts: List of text strings
            batch_size: Batch size for encoding

        Returns:
            numpy array of shape (len(texts), embedding_dim), normalized
        """
        # Separate cached and uncached texts
        results = [None] * len(texts)
        uncached_indices = []
        uncached_texts = []

        for i, text in enumerate(texts):
            text_hash = self._hash_text(text)
            if text_hash in self._cache:
                self._cache_hits += 1
                results[i] = self._cache[text_hash]
            else:
                self._cache_misses += 1
                uncached_indices.append(i)
                uncached_texts.append(text)

        # Generate embeddings only for uncached texts
        if uncached_texts:
            new_embeddings = self.model.encode(
                uncached_texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                show_progress_bar=len(uncached_texts) > 100
            )

            # Normalize new embeddings
            norms = np.linalg.norm(new_embeddings, axis=1, keepdims=True)
            norms = np.where(norms > 0, norms, 1)
            new_embeddings = new_embeddings / norms

            # Store in cache and results
            for idx, text, emb in zip(uncached_indices, uncached_texts, new_embeddings):
                text_hash = self._hash_text(text)

                # Cache size management
                if len(self._cache) >= self._cache_size:
                    remove_count = max(1, self._cache_size // 10)
                    for _ in range(remove_count):
                        self._cache.pop(next(iter(self._cache)))

                self._cache[text_hash] = emb
                results[idx] = emb

        return np.array(results)

    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        total = self._cache_hits + self._cache_misses
        hit_rate = (self._cache_hits / total * 100) if total > 0 else 0
        return {
            "size": len(self._cache),
            "max_size": self._cache_size,
            "hits": self._cache_hits,
            "misses": self._cache_misses,
            "hit_rate": f"{hit_rate:.1f}%"
        }
