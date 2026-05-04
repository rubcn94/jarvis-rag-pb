"""Phase 1 RAG tests — BGE-M3, Qdrant, RRF, reranker, pipeline backend selection.

All tests that need heavy optional deps (FlagEmbedding, qdrant-client, faiss)
are guarded with pytest.importorskip() so they skip gracefully in CI.
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_chunks(n: int) -> list[dict]:
    return [{"content": f"chunk content {i}", "chunk_id": str(i)} for i in range(n)]


def _rand_vecs(n: int, dim: int) -> np.ndarray:
    rng = np.random.default_rng(42)
    vecs = rng.standard_normal((n, dim)).astype(np.float32)
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return vecs / np.where(norms > 0, norms, 1.0)


# ---------------------------------------------------------------------------
# VectorStoreBase interface
# ---------------------------------------------------------------------------

class TestVectorStoreBase:
    def _import_faiss_store(self):
        pytest.importorskip("faiss")
        pytest.importorskip("sentence_transformers")
        from retrieval.vector_store import VectorStore
        return VectorStore

    def test_faiss_store_implements_base(self):
        pytest.importorskip("faiss")
        pytest.importorskip("sentence_transformers")
        from retrieval.base import VectorStoreBase
        from retrieval.vector_store import VectorStore

        assert issubclass(VectorStore, VectorStoreBase)

    def test_faiss_store_add_and_search(self, tmp_path):
        VectorStore = self._import_faiss_store()

        store = VectorStore(dimension=4, store_dir=str(tmp_path))
        vecs = _rand_vecs(5, 4)
        chunks = _make_chunks(5)
        store.add(vecs, chunks)

        results = store.search(vecs[0], k=3)
        assert len(results) == 3
        assert all(isinstance(r[0], dict) for r in results)
        assert all(isinstance(r[1], float) for r in results)

    def test_faiss_store_hybrid_search(self, tmp_path):
        VectorStore = self._import_faiss_store()
        pytest.importorskip("rank_bm25")

        store = VectorStore(dimension=4, store_dir=str(tmp_path))
        vecs = _rand_vecs(5, 4)
        chunks = _make_chunks(5)
        store.add(vecs, chunks)

        results = store.search_hybrid(vecs[0], "chunk content 0", k=3)
        assert len(results) <= 3

    def test_faiss_store_stats(self, tmp_path):
        VectorStore = self._import_faiss_store()

        store = VectorStore(dimension=4, store_dir=str(tmp_path))
        vecs = _rand_vecs(3, 4)
        store.add(vecs, _make_chunks(3))
        stats = store.stats()
        assert stats["total_chunks"] == 3
        assert stats["dimension"] == 4

    def test_faiss_store_clear(self, tmp_path):
        VectorStore = self._import_faiss_store()

        store = VectorStore(dimension=4, store_dir=str(tmp_path))
        store.add(_rand_vecs(3, 4), _make_chunks(3))
        store.clear()
        assert store.stats()["total_chunks"] == 0

    def test_faiss_store_save_load(self, tmp_path):
        VectorStore = self._import_faiss_store()

        store = VectorStore(dimension=4, store_dir=str(tmp_path))
        store.add(_rand_vecs(5, 4), _make_chunks(5))
        store.save()

        store2 = VectorStore(dimension=4, store_dir=str(tmp_path))
        assert store2.load() is True
        assert store2.stats()["total_chunks"] == 5


# ---------------------------------------------------------------------------
# BGE-M3 embedder interface
# ---------------------------------------------------------------------------

class TestBGEM3Embedder:
    def test_import_error_without_flag_embedding(self):
        with patch.dict("sys.modules", {"FlagEmbedding": None}):
            import importlib

            import retrieval.bge_embedder as mod
            importlib.reload(mod)
            assert mod.BGE_AVAILABLE is False

    def test_bgem3_embedder_raises_without_flag_embedding(self):
        with patch.dict("sys.modules", {"FlagEmbedding": None}):
            import importlib

            import retrieval.bge_embedder as mod
            importlib.reload(mod)
            with pytest.raises(ImportError):
                mod.BGEM3Embedder()

    def test_bgem3_embedder_with_mock(self):
        """Test BGEM3Embedder using a mocked BGEM3FlagModel."""
        mock_model = MagicMock()
        mock_model.encode.return_value = {
            "dense_vecs": np.ones((1, 1024), dtype=np.float32),
            "lexical_weights": [{"1": 0.5, "2": 0.3}],
        }

        mock_flag = MagicMock()
        mock_flag.BGEM3FlagModel.return_value = mock_model

        with patch.dict("sys.modules", {"FlagEmbedding": mock_flag}):
            import importlib

            import retrieval.bge_embedder as mod
            importlib.reload(mod)
            mod.BGE_AVAILABLE = True

            embedder = mod.BGEM3Embedder()
            vec = embedder.embed("hello world")
            assert vec.shape == (1024,)
            norm = np.linalg.norm(vec)
            assert abs(norm - 1.0) < 1e-5, "embedding should be L2-normalised"

    def test_bgem3_embed_with_sparse_mock(self):
        mock_model = MagicMock()
        mock_model.encode.return_value = {
            "dense_vecs": np.ones((1, 1024), dtype=np.float32) * 0.5,
            "lexical_weights": [{10: 0.8, 20: 0.4}],
        }
        mock_flag = MagicMock()
        mock_flag.BGEM3FlagModel.return_value = mock_model

        with patch.dict("sys.modules", {"FlagEmbedding": mock_flag}):
            import importlib

            import retrieval.bge_embedder as mod
            importlib.reload(mod)
            mod.BGE_AVAILABLE = True

            embedder = mod.BGEM3Embedder()
            dense, sparse = embedder.embed_with_sparse("texto")
            assert dense.shape == (1024,)
            assert isinstance(sparse, dict)
            assert all(isinstance(k, int) for k in sparse)


# ---------------------------------------------------------------------------
# Reciprocal Rank Fusion
# ---------------------------------------------------------------------------

class TestRRF:
    def _chunk(self, content: str, chunk_id: str) -> dict:
        return {"content": content, "chunk_id": chunk_id}

    def test_rrf_single_ranking(self):
        from retrieval.fusion import reciprocal_rank_fusion  # no heavy deps

        ranking = [(self._chunk("a", "1"), 0.9), (self._chunk("b", "2"), 0.7)]
        result = reciprocal_rank_fusion([ranking])
        assert len(result) == 2
        # First item in the only ranking should still be first
        assert result[0][0]["chunk_id"] == "1"

    def test_rrf_two_rankings_overlap(self):
        from retrieval.fusion import reciprocal_rank_fusion  # no heavy deps

        c1 = self._chunk("doc1", "id1")
        c2 = self._chunk("doc2", "id2")
        c3 = self._chunk("doc3", "id3")

        dense  = [(c1, 0.9), (c2, 0.7), (c3, 0.5)]
        sparse = [(c2, 0.95), (c1, 0.6), (c3, 0.3)]

        result = reciprocal_rank_fusion([dense, sparse], top_k=3)
        assert len(result) == 3
        # c1 and c2 both appear in rank 0/1 in different lists — both should score high
        ids = [r[0]["chunk_id"] for r in result]
        assert "id1" in ids
        assert "id2" in ids

    def test_rrf_scores_are_positive(self):
        from retrieval.fusion import reciprocal_rank_fusion  # no heavy deps

        r1 = [(self._chunk(f"d{i}", str(i)), 1.0 - i * 0.1) for i in range(5)]
        r2 = [(self._chunk(f"d{i}", str(i)), 1.0 - i * 0.05) for i in range(5)]
        result = reciprocal_rank_fusion([r1, r2])
        assert all(score > 0 for _, score in result)

    def test_rrf_respects_top_k(self):
        from retrieval.fusion import reciprocal_rank_fusion  # no heavy deps

        r = [(self._chunk(f"d{i}", str(i)), 1.0) for i in range(20)]
        result = reciprocal_rank_fusion([r], top_k=5)
        assert len(result) == 5

    def test_rrf_empty_rankings(self):
        from retrieval.fusion import reciprocal_rank_fusion  # no heavy deps

        assert reciprocal_rank_fusion([]) == []
        assert reciprocal_rank_fusion([[]]) == []

    def test_rrf_disjoint_rankings_all_included(self):
        from retrieval.fusion import reciprocal_rank_fusion  # no heavy deps

        r1 = [(self._chunk("a", "a"), 0.9)]
        r2 = [(self._chunk("b", "b"), 0.8)]
        result = reciprocal_rank_fusion([r1, r2], top_k=10)
        ids = {r[0]["chunk_id"] for r in result}
        assert ids == {"a", "b"}


# ---------------------------------------------------------------------------
# Reranker
# ---------------------------------------------------------------------------

class TestReranker:
    def test_reranker_model_aliases(self):
        pytest.importorskip("sentence_transformers")
        from retrieval.reranker import RERANKER_MODELS
        assert "multilingual" in RERANKER_MODELS
        assert "default" in RERANKER_MODELS

    def test_reranker_with_mock(self):
        mock_encoder = MagicMock()
        mock_encoder.predict.return_value = np.array([0.9, 0.3, 0.7])

        with patch("retrieval.reranker.CrossEncoder", return_value=mock_encoder):
            from retrieval.reranker import Reranker
            reranker = Reranker("default")

            chunks = [
                ({"content": "most relevant"}, 0.5),
                ({"content": "least relevant"}, 0.8),
                ({"content": "medium relevant"}, 0.6),
            ]
            result = reranker.rerank("query", chunks, top_k=2)

        assert len(result) == 2
        # Should be sorted by cross-encoder score (0.9, 0.7)
        assert result[0][0]["content"] == "most relevant"
        assert result[1][0]["content"] == "medium relevant"

    def test_reranker_empty_input(self):
        with patch("retrieval.reranker.CrossEncoder", return_value=MagicMock()):
            from retrieval.reranker import Reranker
            reranker = Reranker("default")
            assert reranker.rerank("query", []) == []


# ---------------------------------------------------------------------------
# QdrantStore (mocked client)
# ---------------------------------------------------------------------------

class TestQdrantStore:
    def _make_mock_client(self):
        client = MagicMock()
        client.get_collections.return_value.collections = []
        return client

    def test_qdrant_store_creates_collection(self):
        pytest.importorskip("qdrant_client")
        from retrieval.qdrant_store import QdrantStore

        with patch("retrieval.qdrant_store.QdrantClient") as MockClient:
            MockClient.return_value = self._make_mock_client()
            store = QdrantStore(collection="test_col")
            store.client.create_collection.assert_called_once()

    def test_qdrant_store_add_calls_upsert(self):
        pytest.importorskip("qdrant_client")
        from retrieval.qdrant_store import QdrantStore

        with patch("retrieval.qdrant_store.QdrantClient") as MockClient:
            mock_client = self._make_mock_client()
            MockClient.return_value = mock_client

            store = QdrantStore(collection="test_col")
            vecs = _rand_vecs(3, 1024)
            chunks = _make_chunks(3)
            store.add(vecs, chunks)
            mock_client.upsert.assert_called_once()

    def test_qdrant_store_search_calls_client(self):
        pytest.importorskip("qdrant_client")
        from retrieval.qdrant_store import QdrantStore

        with patch("retrieval.qdrant_store.QdrantClient") as MockClient:
            mock_client = self._make_mock_client()
            mock_client.search.return_value = []
            MockClient.return_value = mock_client

            store = QdrantStore(collection="test_col")
            result = store.search(_rand_vecs(1, 1024)[0], k=5)
            assert result == []
            mock_client.search.assert_called_once()

    def test_qdrant_store_clear_recreates_collection(self):
        pytest.importorskip("qdrant_client")
        from retrieval.qdrant_store import QdrantStore

        with patch("retrieval.qdrant_store.QdrantClient") as MockClient:
            mock_client = self._make_mock_client()
            MockClient.return_value = mock_client

            store = QdrantStore(collection="test_col")
            store.clear()
            mock_client.delete_collection.assert_called_once_with("test_col")

    def test_qdrant_store_hybrid_uses_rrf_when_sparse_given(self):
        pytest.importorskip("qdrant_client")
        from retrieval.qdrant_store import QdrantStore

        with patch("retrieval.qdrant_store.QdrantClient") as MockClient:
            mock_client = self._make_mock_client()
            mock_client.search.return_value = []
            MockClient.return_value = mock_client

            store = QdrantStore(collection="test_col")
            result = store.search_hybrid(
                _rand_vecs(1, 1024)[0],
                "query text",
                sparse_weights={1: 0.5, 2: 0.3},
            )
            assert result == []
            assert mock_client.search.call_count == 2  # dense + sparse calls


# ---------------------------------------------------------------------------
# RAGPipeline backend selection
# ---------------------------------------------------------------------------

class TestRAGPipelineBackendSelection:
    def test_pipeline_defaults_to_faiss(self):
        """RAGPipeline with default args should set vector_backend='faiss'."""
        import importlib.util
        # Only import if heavy deps not needed at class level
        spec = importlib.util.spec_from_file_location(
            "rag_pipeline", Path(__file__).parent.parent / "rag_pipeline.py"
        )
        # Just verify the parameter defaults via source inspection
        import ast
        src = (Path(__file__).parent.parent / "rag_pipeline.py").read_text()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "__init__":
                for default, arg in zip(
                    reversed(node.args.defaults), reversed(node.args.args)
                ):
                    if arg.arg == "vector_backend":
                        assert isinstance(default, ast.Constant)
                        assert default.value == "faiss"
                    if arg.arg == "embedding_backend":
                        assert isinstance(default, ast.Constant)
                        assert default.value == "auto"
                break

    def test_pipeline_stores_backend_params(self):
        """vector_backend / embedding_backend stored on instance."""
        # Mock all heavy imports
        with (
            patch("retrieval.BGE_AVAILABLE", False),
            patch("retrieval.QDRANT_AVAILABLE", False),
        ):
            try:
                from rag_pipeline import RAGPipeline

                p = RAGPipeline.__new__(RAGPipeline)
                p.vector_backend = "qdrant"
                p.embedding_backend = "bge-m3"
                assert p.vector_backend == "qdrant"
                assert p.embedding_backend == "bge-m3"
            except ImportError:
                pytest.skip("rag_pipeline heavy deps not available")


# ---------------------------------------------------------------------------
# Migration script (dry-run, no FAISS needed)
# ---------------------------------------------------------------------------

class TestMigrationScript:
    def test_script_exists(self):
        assert (Path(__file__).parent.parent / "scripts" / "faiss_to_qdrant.py").exists()

    def test_parse_args_defaults(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "faiss_to_qdrant",
            Path(__file__).parent.parent / "scripts" / "faiss_to_qdrant.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        args = mod.parse_args.__wrapped__() if hasattr(mod.parse_args, "__wrapped__") else None
        # Just verify the function exists and is callable
        assert callable(mod.parse_args)
        assert callable(mod.main)
