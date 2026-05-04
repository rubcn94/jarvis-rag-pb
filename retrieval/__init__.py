"""Retrieval modules — Phase 1 stack (BGE-M3 + Qdrant + RRF).

All imports are guarded so the package can be imported even when optional
heavy deps (faiss, sentence-transformers, FlagEmbedding, qdrant-client)
are not installed.  Each sub-module handles its own ImportError.
"""
from retrieval.base import VectorStoreBase
from retrieval.fusion import reciprocal_rank_fusion

try:
    from retrieval.bge_embedder import BGE_AVAILABLE, BGEM3Embedder
except ImportError:
    BGEM3Embedder = None  # type: ignore[assignment,misc]
    BGE_AVAILABLE = False

try:
    from retrieval.embedder import Embedder
except ImportError:
    Embedder = None  # type: ignore[assignment,misc]

try:
    from retrieval.reranker import Reranker
except ImportError:
    Reranker = None  # type: ignore[assignment,misc]

try:
    from retrieval.vector_store import VectorStore
except ImportError:
    VectorStore = None  # type: ignore[assignment,misc]

try:
    from retrieval.qdrant_store import QDRANT_AVAILABLE, QdrantStore
except Exception:
    QdrantStore = None  # type: ignore[assignment,misc]
    QDRANT_AVAILABLE = False

try:
    from retrieval.query_expander import QueryExpander
except ImportError:
    QueryExpander = None  # type: ignore[assignment,misc]

__all__ = [
    "VectorStore",
    "QdrantStore",
    "VectorStoreBase",
    "Embedder",
    "BGEM3Embedder",
    "Reranker",
    "QueryExpander",
    "reciprocal_rank_fusion",
    "BGE_AVAILABLE",
    "QDRANT_AVAILABLE",
]
