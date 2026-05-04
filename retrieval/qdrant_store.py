"""Qdrant vector store — dense + sparse vectors with metadata filtering.

Requires:
  - qdrant-client>=1.12.0  (pip install qdrant-client)
  - Qdrant server running:  docker compose up -d qdrant
"""
import logging
import uuid
from typing import Any

import numpy as np

from retrieval.base import VectorStoreBase
from retrieval.fusion import reciprocal_rank_fusion

logger = logging.getLogger(__name__)

try:
    from qdrant_client import QdrantClient
    from qdrant_client.models import (
        Distance,
        FieldCondition,
        Filter,
        MatchValue,
        NamedSparseVector,
        NamedVector,
        PointStruct,
        SparseIndexParams,
        SparseVector,
        SparseVectorParams,
        VectorParams,
    )
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    logger.warning("qdrant-client not installed. pip install qdrant-client>=1.12.0")


class QdrantStore(VectorStoreBase):
    """Qdrant-backed vector store.

    Supports:
      - Dense search (BGE-M3 1024d)
      - Sparse search (BGE-M3 lexical weights)
      - Hybrid search via Reciprocal Rank Fusion
      - Metadata filtering on any payload field
    """

    DEFAULT_COLLECTION = "jarvis_docs"
    DENSE_DIM = 1024  # BGE-M3

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6333,
        collection: str = DEFAULT_COLLECTION,
    ):
        if not QDRANT_AVAILABLE:
            raise ImportError(
                "qdrant-client required. Run: pip install qdrant-client>=1.12.0"
            )
        self.client = QdrantClient(host=host, port=port, timeout=10)
        self.collection = collection
        self._ensure_collection()
        logger.info(f"QdrantStore connected to {host}:{port} / '{collection}'")

    # ------------------------------------------------------------------
    # VectorStoreBase interface
    # ------------------------------------------------------------------

    def add(
        self,
        embeddings: np.ndarray,
        chunks: list[dict],
        sparse_weights: list[dict[int, float]] | None = None,
    ) -> None:
        """Upload embeddings + chunk payloads to Qdrant.

        Args:
            embeddings:     Dense vectors (N × DENSE_DIM).
            chunks:         Chunk dicts — stored as Qdrant payloads.
            sparse_weights: Optional BGE-M3 lexical weights (one dict per chunk).
        """
        if len(embeddings) != len(chunks):
            raise ValueError("embeddings and chunks must have same length")

        points: list[PointStruct] = []
        for i, (vec, chunk) in enumerate(zip(embeddings, chunks)):
            vectors: dict[str, Any] = {"dense": vec.tolist()}

            if sparse_weights and i < len(sparse_weights):
                sw = sparse_weights[i]
                if sw:
                    vectors["sparse"] = SparseVector(
                        indices=list(sw.keys()),
                        values=[float(v) for v in sw.values()],
                    )

            # Assign a stable chunk_id if missing
            payload = dict(chunk)
            if "chunk_id" not in payload:
                payload["chunk_id"] = str(uuid.uuid4())

            points.append(PointStruct(id=payload["chunk_id"], vector=vectors, payload=payload))

        self.client.upsert(collection_name=self.collection, points=points)
        logger.debug(f"Upserted {len(points)} points to Qdrant '{self.collection}'")

    def search(
        self,
        query_embedding: np.ndarray,
        k: int = 5,
        threshold: float | None = None,
        metadata_filter: dict | None = None,
    ) -> list[tuple[dict, float]]:
        """Dense cosine search."""
        hits = self.client.search(
            collection_name=self.collection,
            query_vector=NamedVector(name="dense", vector=query_embedding.tolist()),
            limit=k,
            score_threshold=threshold,
            query_filter=self._build_filter(metadata_filter),
        )
        return [(hit.payload, hit.score) for hit in hits]

    def search_sparse(
        self,
        sparse_weights: dict[int, float],
        k: int = 20,
        metadata_filter: dict | None = None,
    ) -> list[tuple[dict, float]]:
        """Lexical/sparse search using BGE-M3 sparse vectors."""
        if not sparse_weights:
            return []
        hits = self.client.search(
            collection_name=self.collection,
            query_vector=NamedSparseVector(
                name="sparse",
                vector=SparseVector(
                    indices=list(sparse_weights.keys()),
                    values=[float(v) for v in sparse_weights.values()],
                ),
            ),
            limit=k,
            query_filter=self._build_filter(metadata_filter),
        )
        return [(hit.payload, hit.score) for hit in hits]

    def search_hybrid(
        self,
        query_embedding: np.ndarray,
        query_text: str,
        k: int = 5,
        alpha: float = 0.7,
        threshold: float | None = None,
        sparse_weights: dict[int, float] | None = None,
    ) -> list[tuple[dict, float]]:
        """Hybrid search: dense + sparse via RRF (falls back to dense-only)."""
        if sparse_weights:
            dense_results = self.search(query_embedding, k=k * 4)
            sparse_results = self.search_sparse(sparse_weights, k=k * 4)
            return reciprocal_rank_fusion([dense_results, sparse_results], top_k=k)
        return self.search(query_embedding, k=k, threshold=threshold)

    def save(self) -> None:
        pass  # Qdrant persists automatically to disk

    def load(self) -> bool:
        try:
            info = self.client.get_collection(self.collection)
            count = info.points_count or 0
            logger.info(f"Qdrant '{self.collection}': {count} points loaded")
            return True
        except Exception as exc:
            logger.warning(f"Could not load Qdrant collection: {exc}")
            return False

    def clear(self) -> None:
        self.client.delete_collection(self.collection)
        self._ensure_collection()
        logger.info(f"Cleared Qdrant collection '{self.collection}'")

    def stats(self) -> dict:
        try:
            info = self.client.get_collection(self.collection)
            return {
                "total_chunks": info.points_count or 0,
                "dimension": self.DENSE_DIM,
                "backend": "qdrant",
            }
        except Exception:
            return {"total_chunks": 0, "dimension": self.DENSE_DIM, "backend": "qdrant"}

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _ensure_collection(self) -> None:
        existing = {c.name for c in self.client.get_collections().collections}
        if self.collection not in existing:
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config={
                    "dense": VectorParams(size=self.DENSE_DIM, distance=Distance.COSINE),
                },
                sparse_vectors_config={
                    "sparse": SparseVectorParams(
                        index=SparseIndexParams(on_disk=False)
                    ),
                },
            )
            logger.info(f"Created Qdrant collection '{self.collection}'")

    @staticmethod
    def _build_filter(metadata_filter: dict | None) -> Filter | None:
        if not metadata_filter:
            return None
        conditions = [
            FieldCondition(key=k, match=MatchValue(value=v))
            for k, v in metadata_filter.items()
        ]
        return Filter(must=conditions)
