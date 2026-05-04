"""Semantic Matcher - ML-based semantic similarity using sentence-transformers.

Uses lightweight multilingual models to understand:
- Synonyms: "browser" ≈ "navegador"
- Semantic similarity: "abre chrome" ≈ "ejecuta navegador"
- Intent matching: "quiero ver videos" → youtube
"""

import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

# Try to import sentence-transformers (optional dependency)
try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning(
        "sentence-transformers not available. "
        "Install with: pip install sentence-transformers"
    )


class SemanticMatcher:
    """ML-based semantic similarity matcher."""

    def __init__(
        self,
        model_name: str = 'paraphrase-multilingual-MiniLM-L12-v2',
        cache_dir: Path | None = None
    ):
        """Initialize semantic matcher.

        Args:
            model_name: Sentence-transformers model name
            cache_dir: Model cache directory (default: ~/.jarvis/models)
        """
        self.model_name = model_name
        self.model = None
        self.resource_embeddings: dict[str, np.ndarray] = {}
        self.available = SENTENCE_TRANSFORMERS_AVAILABLE

        if cache_dir is None:
            cache_dir = Path.home() / '.jarvis' / 'models'
            cache_dir.mkdir(parents=True, exist_ok=True)

        self.cache_dir = cache_dir

        if not self.available:
            logger.warning("SemanticMatcher disabled (sentence-transformers not installed)")
            return

        try:
            self._load_model()
        except Exception as e:
            logger.error(f"Failed to load semantic model: {e}")
            self.available = False

    def _load_model(self):
        """Load sentence-transformers model."""
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            return

        try:
            logger.info(f"Loading semantic model: {self.model_name}")
            self.model = SentenceTransformer(
                self.model_name,
                cache_folder=str(self.cache_dir)
            )
            logger.info("Semantic model loaded successfully")
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            raise

    def encode(self, text: str) -> np.ndarray | None:
        """Encode text to embedding vector.

        Args:
            text: Text to encode

        Returns:
            Embedding vector or None if unavailable
        """
        if not self.available or self.model is None:
            return None

        try:
            embedding = self.model.encode(text, convert_to_numpy=True)
            return embedding
        except Exception as e:
            logger.error(f"Error encoding text: {e}")
            return None

    def similarity(self, text1: str, text2: str) -> float | None:
        """Calculate semantic similarity between two texts.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity score (0.0-1.0) or None if unavailable
        """
        if not self.available or self.model is None:
            return None

        try:
            emb1 = self.encode(text1)
            emb2 = self.encode(text2)

            if emb1 is None or emb2 is None:
                return None

            score = cosine_similarity([emb1], [emb2])[0][0]
            return float(score)
        except Exception as e:
            logger.error(f"Error calculating similarity: {e}")
            return None

    def find_most_similar(
        self,
        query: str,
        candidates: list[str],
        threshold: float = 0.5
    ) -> tuple[str, float] | None:
        """Find most similar candidate to query.

        Args:
            query: Query text
            candidates: List of candidate texts
            threshold: Minimum similarity threshold

        Returns:
            Tuple of (best_match, score) or None
        """
        if not self.available or self.model is None or not candidates:
            return None

        try:
            query_emb = self.encode(query)
            if query_emb is None:
                return None

            best_match = None
            best_score = 0.0

            for candidate in candidates:
                candidate_emb = self.encode(candidate)
                if candidate_emb is None:
                    continue

                score = cosine_similarity([query_emb], [candidate_emb])[0][0]
                if score > best_score and score >= threshold:
                    best_score = score
                    best_match = candidate

            if best_match:
                logger.debug(f"Most similar: '{query}' → '{best_match}' (score: {best_score:.2f})")
                return (best_match, float(best_score))

            return None
        except Exception as e:
            logger.error(f"Error finding similar: {e}")
            return None

    def precompute_embeddings(self, resources: dict[str, list[str]]):
        """Precompute embeddings for known resources.

        Args:
            resources: Dict mapping resource names to description/aliases
        """
        if not self.available or self.model is None:
            return

        try:
            logger.info(f"Precomputing embeddings for {len(resources)} resources...")
            for resource, descriptions in resources.items():
                # Encode all descriptions/aliases for this resource
                embeddings = []
                for desc in descriptions:
                    emb = self.encode(desc)
                    if emb is not None:
                        embeddings.append(emb)

                if embeddings:
                    # Average embeddings for this resource
                    avg_embedding = np.mean(embeddings, axis=0)
                    self.resource_embeddings[resource] = avg_embedding

            logger.info(f"Precomputed {len(self.resource_embeddings)} resource embeddings")
        except Exception as e:
            logger.error(f"Error precomputing embeddings: {e}")

    def match_resource(
        self,
        query: str,
        threshold: float = 0.6
    ) -> tuple[str, float] | None:
        """Match query to precomputed resource embeddings.

        Args:
            query: Query text
            threshold: Minimum similarity threshold

        Returns:
            Tuple of (resource, score) or None
        """
        if not self.available or self.model is None or not self.resource_embeddings:
            return None

        try:
            query_emb = self.encode(query)
            if query_emb is None:
                return None

            best_match = None
            best_score = 0.0

            for resource, resource_emb in self.resource_embeddings.items():
                score = cosine_similarity([query_emb], [resource_emb])[0][0]
                if score > best_score and score >= threshold:
                    best_score = score
                    best_match = resource

            if best_match:
                logger.debug(f"Matched resource: '{query}' → '{best_match}' (score: {best_score:.2f})")
                return (best_match, float(best_score))

            return None
        except Exception as e:
            logger.error(f"Error matching resource: {e}")
            return None

    def is_available(self) -> bool:
        """Check if semantic matching is available.

        Returns:
            True if available, False otherwise
        """
        return self.available and self.model is not None

    def get_model_info(self) -> dict:
        """Get model information.

        Returns:
            Model info dict
        """
        return {
            'available': self.available,
            'model_name': self.model_name if self.available else None,
            'cache_dir': str(self.cache_dir),
            'precomputed_resources': len(self.resource_embeddings)
        }
