"""FAISS-based vector store with persistence + BM25 hybrid search.

Implements VectorStoreBase so it can be swapped with QdrantStore.
The class name VectorStore is kept for backward compatibility.
"""
import logging
import pickle
from pathlib import Path

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from retrieval.base import VectorStoreBase

logger = logging.getLogger(__name__)


class VectorStore(VectorStoreBase):
    """FAISS vector store with metadata persistence + BM25 hybrid."""

    def __init__(self, dimension: int, store_dir: str = "vectorstore", max_chunks: int = 50000):
        """
        Initialize vector store.

        Args:
            dimension: Embedding dimension
            store_dir: Directory for persistence
            max_chunks: Maximum number of chunks to keep (rolling window, default: 50000)
        """
        self.dimension = dimension
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(exist_ok=True)
        self.max_chunks = max_chunks

        # FAISS index (using inner product for cosine similarity with normalized vectors)
        self.index = faiss.IndexFlatIP(dimension)

        # Metadata storage (parallel to index)
        self.chunks: list[dict] = []

        # Store embeddings for rolling window support
        self.embeddings: list[np.ndarray] = []

        # BM25 index for keyword search
        self.bm25 = None
        self.tokenized_corpus = []
        self._bm25_stale = True  # Flag to track if BM25 needs rebuild

        # File paths
        self.index_path = self.store_dir / "faiss.index"
        self.metadata_path = self.store_dir / "metadata.pkl"
        self.bm25_path = self.store_dir / "bm25.pkl"

    def add(self, embeddings: np.ndarray, chunks: list[dict]):
        """
        Add embeddings and chunks to store.

        Args:
            embeddings: numpy array (N, dimension)
            chunks: List of chunk dicts with metadata
        """
        if len(embeddings) != len(chunks):
            raise ValueError("Embeddings and chunks must have same length")

        # Store embeddings for rolling window
        for emb in embeddings:
            self.embeddings.append(emb.astype(np.float32))

        # Add to FAISS
        self.index.add(embeddings.astype(np.float32))

        # Store metadata
        self.chunks.extend(chunks)

        # Apply rolling window if exceeding max_chunks
        if len(self.chunks) > self.max_chunks:
            self._apply_rolling_window()

        # Mark BM25 as stale (will be rebuilt lazily on next hybrid search)
        self._bm25_stale = True

    def _apply_rolling_window(self):
        """Apply rolling window to keep only the most recent max_chunks."""
        if len(self.chunks) <= self.max_chunks:
            return

        # Calculate how many chunks to remove
        num_to_remove = len(self.chunks) - self.max_chunks

        # Keep only the most recent chunks and embeddings
        self.chunks = self.chunks[num_to_remove:]
        self.embeddings = self.embeddings[num_to_remove:]

        # Rebuild FAISS index from scratch with remaining embeddings
        # (FAISS doesn't support efficient deletion, so we rebuild)
        self.index = faiss.IndexFlatIP(self.dimension)

        if self.embeddings:
            # Re-add all remaining embeddings
            embeddings_array = np.vstack(self.embeddings)
            self.index.add(embeddings_array)

        logger.info(f"Rolling window applied: removed {num_to_remove} oldest chunks (kept {len(self.chunks)} most recent)")

    def _rebuild_bm25(self):
        """Rebuild BM25 index from current chunks (lazy - only when needed)."""
        if not self.chunks:
            self.bm25 = None
            self.tokenized_corpus = []
            self._bm25_stale = False
            return

        # Tokenize all chunks (simple lowercase split)
        self.tokenized_corpus = [
            chunk.get('content', chunk.get('text', '')).lower().split()
            for chunk in self.chunks
        ]

        # Build BM25 index
        self.bm25 = BM25Okapi(self.tokenized_corpus)
        self._bm25_stale = False  # Mark as up-to-date

    def search(self, query_embedding: np.ndarray, k: int = 5,
               threshold: float | None = None) -> list[tuple[dict, float]]:
        """
        Search for similar chunks using cosine similarity (vector only).

        Args:
            query_embedding: Query vector (dimension,), normalized
            k: Number of results
            threshold: Optional similarity threshold (cosine similarity, 0-1)
                      Higher = more similar. Default 0.7 if provided.

        Returns:
            List of (chunk_dict, similarity_score) tuples, sorted by similarity (high to low)
        """
        if self.index.ntotal == 0:
            return []

        # Ensure 2D array
        query = query_embedding.reshape(1, -1).astype(np.float32)

        # Search (returns inner product scores, which equals cosine similarity for normalized vectors)
        scores, indices = self.index.search(query, min(k, self.index.ntotal))

        # Filter by threshold and return
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:  # FAISS returns -1 for missing results
                continue
            if threshold is not None and score < threshold:  # Score must be >= threshold
                continue
            results.append((self.chunks[idx], float(score)))

        return results

    def search_hybrid(self, query_embedding: np.ndarray, query_text: str,
                      k: int = 5, alpha: float = 0.7,
                      threshold: float | None = None) -> list[tuple[dict, float]]:
        """
        Hybrid search: Vector (semantic) + BM25 (keyword).

        Args:
            query_embedding: Query vector (dimension,), normalized
            query_text: Original query text for BM25
            k: Number of results
            alpha: Weight for vector score (0-1). BM25 weight = 1-alpha
                   Default 0.7 = 70% vector, 30% BM25
            threshold: Optional final score threshold

        Returns:
            List of (chunk_dict, hybrid_score) tuples
        """
        if self.index.ntotal == 0:
            return []

        # Recuperar más chunks para fusión (2x k)
        search_k = min(k * 2, self.index.ntotal)

        # 1. Vector scores (cosine similarity)
        query_vec = query_embedding.reshape(1, -1).astype(np.float32)
        vector_scores_raw, indices = self.index.search(query_vec, search_k)

        # Normalizar vector scores a [0, 1]
        vector_scores_raw = vector_scores_raw[0]
        if vector_scores_raw.max() > 0:
            vector_scores_norm = (vector_scores_raw - vector_scores_raw.min()) / \
                                 (vector_scores_raw.max() - vector_scores_raw.min() + 1e-10)
        else:
            vector_scores_norm = vector_scores_raw

        # 2. BM25 scores (rebuild if stale)
        if self._bm25_stale:
            self._rebuild_bm25()

        if self.bm25 is not None:
            query_tokens = query_text.lower().split()
            bm25_scores_raw = np.array(self.bm25.get_scores(query_tokens))

            # Normalizar BM25 scores a [0, 1]
            if bm25_scores_raw.max() > 0:
                bm25_scores_norm = (bm25_scores_raw - bm25_scores_raw.min()) / \
                                   (bm25_scores_raw.max() - bm25_scores_raw.min() + 1e-10)
            else:
                bm25_scores_norm = bm25_scores_raw
        else:
            # Si no hay BM25, usar solo vector
            bm25_scores_norm = np.zeros(len(self.chunks))

        # 3. Calcular scores híbridos
        hybrid_scores = {}
        for i, idx in enumerate(indices[0]):
            if idx == -1:
                continue

            vec_score = vector_scores_norm[i]
            bm25_score = bm25_scores_norm[idx]

            # Fusión lineal
            final_score = alpha * vec_score + (1 - alpha) * bm25_score
            hybrid_scores[idx] = final_score

        # 4. Ordenar por score híbrido
        sorted_indices = sorted(hybrid_scores.keys(), key=hybrid_scores.get, reverse=True)

        # 5. Filtrar por threshold y retornar top-k
        results = []
        for idx in sorted_indices[:k]:
            score = hybrid_scores[idx]
            if threshold is not None and score < threshold:
                continue
            results.append((self.chunks[idx], float(score)))

        return results

    def save(self):
        """Persist index, metadata, and BM25 to disk."""
        # Save FAISS index
        faiss.write_index(self.index, str(self.index_path))

        # Save metadata
        with open(self.metadata_path, "wb") as f:
            pickle.dump(self.chunks, f)

        # Save BM25
        with open(self.bm25_path, "wb") as f:
            pickle.dump({
                'bm25': self.bm25,
                'tokenized_corpus': self.tokenized_corpus
            }, f)

    def load(self) -> bool:
        """
        Load index, metadata, and BM25 from disk.

        Returns:
            True if loaded successfully, False if files don't exist
        """
        if not self.index_path.exists() or not self.metadata_path.exists():
            return False

        # Load FAISS index
        self.index = faiss.read_index(str(self.index_path))

        # Load metadata
        with open(self.metadata_path, "rb") as f:
            self.chunks = pickle.load(f)

        # Load BM25 (opcional, rebuild si no existe)
        if self.bm25_path.exists():
            with open(self.bm25_path, "rb") as f:
                data = pickle.load(f)
                self.bm25 = data['bm25']
                self.tokenized_corpus = data['tokenized_corpus']
                self._bm25_stale = False  # Loaded from disk, up-to-date
        else:
            # Rebuild BM25 si no se guardó antes (will be built lazily on first search)
            self._bm25_stale = True

        return True

    def clear(self):
        """Clear all data."""
        self.index.reset()
        self.chunks = []
        self.bm25 = None
        self.tokenized_corpus = []
        self._bm25_stale = True

    def stats(self) -> dict:
        """Get store statistics."""
        # Aggregate chunks by file
        files_dict = {}
        for chunk in self.chunks:
            filepath = chunk.get("file_path", "Unknown")
            filename = chunk.get("filename", "Unknown")

            if filepath not in files_dict:
                files_dict[filepath] = {
                    "name": filename,
                    "path": filepath,
                    "chunks": 0,
                    "tokens": 0
                }

            files_dict[filepath]["chunks"] += 1
            files_dict[filepath]["tokens"] += chunk.get("tokens", 0)

        # Convert to list sorted by chunks (descending)
        files_list = sorted(files_dict.values(), key=lambda x: x["chunks"], reverse=True)

        return {
            "total_chunks": self.index.ntotal,
            "dimension": self.dimension,
            "total_tokens": sum(c.get("tokens", 0) for c in self.chunks),
            "files": files_list
        }
