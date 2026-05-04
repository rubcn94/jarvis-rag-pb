"""Pattern Learner - Main orchestrator for all learning systems.

Combines:
- UserAliasRegistry: Custom aliases
- CommandPatternMatcher: Command normalization
- PreferenceLearner: Behavioral preferences
- SemanticMatcher: ML-based similarity (optional)
"""

import logging
from pathlib import Path
from typing import Any

from .alias_registry import UserAliasRegistry
from .pattern_matcher import CommandPatternMatcher
from .preference_learner import PreferenceLearner
from .semantic_matcher import SemanticMatcher

logger = logging.getLogger(__name__)


class PatternLearner:
    """Main pattern learning system orchestrator."""

    def __init__(
        self,
        storage_dir: Path | None = None,
        enable_ml: bool = True
    ):
        """Initialize pattern learner.

        Args:
            storage_dir: Base directory for storage (default: ~/.jarvis)
            enable_ml: Enable ML-based semantic matching
        """
        if storage_dir is None:
            storage_dir = Path.home() / '.jarvis'
            storage_dir.mkdir(exist_ok=True)

        self.storage_dir = storage_dir

        # Initialize subsystems
        logger.info("Initializing PatternLearner...")

        self.alias_registry = UserAliasRegistry(
            storage_path=storage_dir / 'user_aliases.json'
        )

        self.pattern_matcher = CommandPatternMatcher()

        self.preference_learner = PreferenceLearner(
            storage_path=storage_dir / 'user_preferences.json'
        )

        self.semantic_matcher = None
        if enable_ml:
            try:
                self.semantic_matcher = SemanticMatcher(
                    cache_dir=storage_dir / 'models'
                )
                if self.semantic_matcher.is_available():
                    logger.info("✓ ML semantic matching enabled")
                else:
                    logger.warning("✗ ML semantic matching unavailable")
                    self.semantic_matcher = None
            except Exception as e:
                logger.warning(f"Failed to initialize semantic matcher: {e}")
                self.semantic_matcher = None

        logger.info("PatternLearner initialized successfully")

    def process_query(self, query: str) -> str:
        """Process query through all learning systems.

        Pipeline:
        1. Normalize command FIRST (abre yt → yt)
        2. Resolve aliases (yt → youtube)
        3. Correct typos (youtub → youtube)
        4. (Optional) ML semantic matching

        Args:
            query: Raw user query

        Returns:
            Processed query
        """
        original = query
        processed = query

        # Step 1: Normalize command FIRST (remove action verbs)
        # This allows: "abre yt" → "yt" → (then resolve alias) → "youtube"
        normalized = self.pattern_matcher.normalize(processed)
        if normalized != processed:
            logger.info(f"[Normalize] {processed} → {normalized}")
            processed = normalized

        # Step 2: Resolve aliases AFTER normalization
        # This resolves: "yt" → "youtube"
        resolved = self.alias_registry.resolve_alias(processed)
        if resolved != processed:
            logger.info(f"[Alias] {processed} → {resolved}")
            processed = resolved

        # Step 3: Typo correction
        corrected = self.pattern_matcher.correct_typo(processed)
        if corrected:
            logger.info(f"[Typo] {processed} → {corrected}")
            processed = corrected

        if processed != original:
            logger.info(f"📝 Final: '{original}' → '{processed}'")

        return processed

    def learn_alias(
        self,
        alias: str,
        canonical: str,
        confidence: float = 1.0,
        source: str = "manual"
    ) -> bool:
        """Learn a new alias.

        Args:
            alias: Short form (e.g., "yt")
            canonical: Full form (e.g., "youtube")
            confidence: Confidence score (0.0-1.0)
            source: How it was learned

        Returns:
            True if learned, False otherwise
        """
        return self.alias_registry.learn_alias(alias, canonical, confidence, source)

    def record_interaction(
        self,
        resource: str,
        choice: dict[str, Any],
        context: dict[str, Any] | None = None
    ):
        """Record an interaction to learn preferences.

        Args:
            resource: Resource name
            choice: What was chosen (e.g., {"browser": "chrome"})
            context: Optional context
        """
        self.preference_learner.record_interaction(resource, choice, context)

    def get_preference(
        self,
        resource: str,
        preference_type: str,
        min_confidence: float = 0.7
    ) -> Any | None:
        """Get learned preference for a resource.

        Args:
            resource: Resource name
            preference_type: Preference type (e.g., "browser")
            min_confidence: Minimum confidence threshold

        Returns:
            Preferred value or None
        """
        return self.preference_learner.get_preference(
            resource, preference_type, min_confidence
        )

    def find_similar(
        self,
        query: str,
        candidates: list[str],
        threshold: float = 0.6
    ) -> tuple[str, float] | None:
        """Find most similar candidate using ML.

        Args:
            query: Query text
            candidates: List of candidates
            threshold: Minimum similarity

        Returns:
            Tuple of (best_match, score) or None
        """
        # Try ML semantic matching first
        if self.semantic_matcher and self.semantic_matcher.is_available():
            result = self.semantic_matcher.find_most_similar(
                query, candidates, threshold
            )
            if result:
                return result

        # Fallback to fuzzy matching via aliases
        suggestion = self.alias_registry.suggest_alias(query, threshold)
        if suggestion:
            return (suggestion[1], suggestion[2])  # (canonical, score)

        return None

    def suggest_corrections(self, query: str) -> list[dict[str, Any]]:
        """Suggest possible corrections/alternatives for a query.

        Args:
            query: User query

        Returns:
            List of suggestions with scores
        """
        suggestions = []

        # 1. Alias suggestions
        alias_match = self.alias_registry.suggest_alias(query, threshold=0.6)
        if alias_match:
            suggestions.append({
                'type': 'alias',
                'original': query,
                'suggestion': alias_match[1],  # canonical
                'confidence': alias_match[2],
                'reason': f"Similar to known alias '{alias_match[0]}'"
            })

        # 2. Pattern normalization
        normalized = self.pattern_matcher.normalize(query)
        if normalized != query.lower():
            suggestions.append({
                'type': 'normalization',
                'original': query,
                'suggestion': normalized,
                'confidence': 1.0,
                'reason': 'Removed unnecessary words'
            })

        # 3. Typo correction
        corrected = self.pattern_matcher.correct_typo(query)
        if corrected:
            suggestions.append({
                'type': 'typo',
                'original': query,
                'suggestion': corrected,
                'confidence': 0.8,
                'reason': 'Possible typo correction'
            })

        return suggestions

    def update_known_resources(self, resources: list[str]):
        """Update list of known resources for matching.

        Args:
            resources: List of resource names
        """
        self.pattern_matcher.update_known_resources(resources)

        # Precompute ML embeddings if available
        if self.semantic_matcher and self.semantic_matcher.is_available():
            # Build resource descriptions for embedding
            resource_descs = {r: [r] for r in resources}
            self.semantic_matcher.precompute_embeddings(resource_descs)

    def get_stats(self) -> dict[str, Any]:
        """Get comprehensive learning statistics.

        Returns:
            Statistics dict
        """
        return {
            'aliases': self.alias_registry.get_stats(),
            'preferences': self.preference_learner.get_stats(),
            'ml_available': (
                self.semantic_matcher.is_available()
                if self.semantic_matcher else False
            ),
            'ml_info': (
                self.semantic_matcher.get_model_info()
                if self.semantic_matcher else None
            )
        }

    def export_knowledge(self) -> dict[str, Any]:
        """Export all learned knowledge.

        Returns:
            Complete knowledge export
        """
        return {
            'aliases': self.alias_registry.get_all_aliases(),
            'preferences': {
                resource: self.preference_learner.get_all_preferences(resource)
                for resource in self.preference_learner.preferences.keys()
            },
            'stats': self.get_stats()
        }

    def parse_learn_command(self, command: str) -> tuple[str, str] | None:
        """Parse a learning command from user.

        Examples:
            "yt es youtube" → ("yt", "youtube")
            "yt es igual a youtube" → ("yt", "youtube")
            "aprende que yt es youtube" → ("yt", "youtube")

        Args:
            command: User command

        Returns:
            Tuple of (alias, canonical) or None
        """
        command_lower = command.lower().strip()

        # Pattern 1: "X es Y"
        if ' es ' in command_lower:
            parts = command_lower.split(' es ', 1)
            if len(parts) == 2:
                alias = parts[0].strip().replace('aprende que', '').strip()
                canonical = parts[1].strip().replace('igual a', '').strip()
                if alias and canonical:
                    return (alias, canonical)

        # Pattern 2: "X → Y" or "X -> Y"
        for sep in ['→', '->']:
            if sep in command_lower:
                parts = command_lower.split(sep, 1)
                if len(parts) == 2:
                    alias = parts[0].strip()
                    canonical = parts[1].strip()
                    if alias and canonical:
                        return (alias, canonical)

        return None
