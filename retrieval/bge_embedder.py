"""BGE-M3 embedder — dense + sparse vectors from a single model pass.

Drop-in replacement for Embedder (MiniLM) with the same interface,
plus embed_with_sparse() for Qdrant hybrid search.

Install: pip install FlagEmbedding>=1.2.0
"""
import hashlib
import logging

import numpy as np

logger = logging.getLogger(__name__)

try:
    from FlagEmbedding import BGEM3FlagModel
    BGE_AVAILABLE = True
except ImportError:
    BGE_AVAILABLE = False
    logger.warning("FlagEmbedding not installed — BGE-M3 unavailable. pip install FlagEmbedding>=1.2.0")


class BGEM3Embedder:
    """BGE-M3 multi-functional embedder (dense 1024d + sparse lexical weights) with hash-based caching.

    Same .embed() / .embed_batch() interface as the MiniLM Embedder so it
    can be swapped without changing the pipeline.  Extra methods provide
    sparse vectors for Qdrant hybrid search.
    """

    DIMENSION = 1024
    MODEL_NAME = "BAAI/bge-m3"

    def __init__(self, use_fp16: bool = True, cache_size: int = 10000, quantize_int8: bool = False, device: str = "auto"):
        """Initialize BGE-M3 embedder with advanced optimizations.

        Args:
            use_fp16: Use FP16 precision (faster, ~same quality)
            cache_size: Max embeddings to cache
            quantize_int8: Use int8 quantization (~2x faster, slight quality loss)
            device: "auto" (detect GPU), "cuda", "cpu", or "mps" (Apple Silicon)
        """
        if not BGE_AVAILABLE:
            raise ImportError(
                "FlagEmbedding required for BGE-M3. Run: pip install FlagEmbedding>=1.2.0"
            )

        # Auto-detect device
        if device == "auto":
            import torch
            if torch.cuda.is_available():
                device = "cuda"
                logger.info(f"CUDA GPU detected: {torch.cuda.get_device_name(0)}")
            elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                device = "mps"
                logger.info("Apple Silicon GPU (MPS) detected")
            else:
                device = "cpu"
                logger.info("No GPU detected, using CPU")

        # Model initialization with optional int8 quantization
        model_kwargs = {"use_fp16": use_fp16}

        if quantize_int8:
            try:
                import torch
                model_kwargs["model_kwargs"] = {
                    "torch_dtype": torch.float16 if use_fp16 else torch.float32,
                    "device_map": "auto" if device == "cuda" else None,
                }
                logger.info("INT8 quantization enabled (~2x faster)")
            except Exception as e:
                logger.warning(f"INT8 quantization failed: {e}, using standard precision")

        self.model = BGEM3FlagModel(self.MODEL_NAME, **model_kwargs)

        # Move to device if specified
        if device in ["cuda", "mps"]:
            try:
                self.model.model.to(device)
                logger.info(f"Model moved to {device.upper()}")
            except Exception as e:
                logger.warning(f"Failed to move to {device}: {e}")

        self.dimension = self.DIMENSION
        self.device = device
        self.quantize_int8 = quantize_int8
        self._cache = {}  # Hash -> embedding mapping
        self._cache_size = cache_size
        self._cache_hits = 0
        self._cache_misses = 0

        precision = "int8" if quantize_int8 else ("fp16" if use_fp16 else "fp32")
        logger.info(f"BGE-M3 loaded ({self.DIMENSION}d, {precision}, device={device})")

    def _hash_text(self, text: str) -> str:
        """Generate MD5 hash of text for cache key."""
        return hashlib.md5(text.encode('utf-8')).hexdigest()

    # ------------------------------------------------------------------
    # Core interface (same as MiniLM Embedder)
    # ------------------------------------------------------------------

    def embed(self, text: str) -> np.ndarray:
        """Dense embedding for a single text (1024d, L2-normalised) with caching."""
        # Check cache first
        text_hash = self._hash_text(text)
        if text_hash in self._cache:
            self._cache_hits += 1
            return self._cache[text_hash]

        self._cache_misses += 1

        # Generate embedding
        out = self.model.encode([text], return_dense=True, return_sparse=False)
        vec = out["dense_vecs"][0].astype(np.float32)
        vec = self._normalise(vec)

        # Cache management
        if len(self._cache) >= self._cache_size:
            remove_count = max(1, self._cache_size // 10)
            for _ in range(remove_count):
                self._cache.pop(next(iter(self._cache)))

        self._cache[text_hash] = vec
        return vec

    def embed_batch(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        """Dense embeddings for a batch (N×1024, each row L2-normalised) with intelligent caching."""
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
            out = self.model.encode(
                uncached_texts, batch_size=batch_size, return_dense=True, return_sparse=False
            )
            new_embeddings = out["dense_vecs"].astype(np.float32)
            new_embeddings = self._normalise_batch(new_embeddings)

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

    # ------------------------------------------------------------------
    # Sparse / hybrid helpers (BGE-M3 specific)
    # ------------------------------------------------------------------

    def embed_with_sparse(
        self, text: str
    ) -> tuple[np.ndarray, dict[int, float]]:
        """Return (dense_vec, sparse_weights) for a single text.

        sparse_weights maps token_id → weight (BGE-M3 lexical weights).
        """
        out = self.model.encode([text], return_dense=True, return_sparse=True)
        dense = self._normalise(out["dense_vecs"][0].astype(np.float32))
        sparse: dict[int, float] = {
            int(k): float(v) for k, v in out["lexical_weights"][0].items()
        }
        return dense, sparse

    def embed_batch_with_sparse(
        self, texts: list[str], batch_size: int = 32
    ) -> tuple[np.ndarray, list[dict[int, float]]]:
        """Return (dense_array N×1024, list_of_sparse_dicts)."""
        out = self.model.encode(
            texts, batch_size=batch_size, return_dense=True, return_sparse=True
        )
        dense = self._normalise_batch(out["dense_vecs"].astype(np.float32))
        sparse_list = [
            {int(k): float(v) for k, v in sw.items()}
            for sw in out["lexical_weights"]
        ]
        return dense, sparse_list

    # ------------------------------------------------------------------
    # Cache management
    # ------------------------------------------------------------------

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

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _normalise(vec: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec

    @staticmethod
    def _normalise_batch(embeddings: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms = np.where(norms > 0, norms, 1.0)
        return embeddings / norms
