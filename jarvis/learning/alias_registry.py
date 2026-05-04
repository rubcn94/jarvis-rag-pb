"""User Alias Registry - Learn and resolve custom aliases.

Examples:
    yt → youtube
    nav → navegador
    gh → github
    ytm → youtube music
"""

import json
import logging
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

logger = logging.getLogger(__name__)


class UserAliasRegistry:
    """Learn and manage user-defined aliases."""

    def __init__(self, storage_path: Path | None = None):
        """Initialize alias registry.

        Args:
            storage_path: Path to aliases.json (default: ~/.jarvis/user_aliases.json)
        """
        if storage_path is None:
            jarvis_dir = Path.home() / '.jarvis'
            jarvis_dir.mkdir(exist_ok=True)
            storage_path = jarvis_dir / 'user_aliases.json'

        self.storage_path = Path(storage_path)
        self.aliases: dict[str, dict] = {}
        self._load()

    def _load(self):
        """Load aliases from storage."""
        if not self.storage_path.exists():
            logger.info("No existing aliases found, creating new registry")
            self._save()
            return

        try:
            with open(self.storage_path, encoding='utf-8') as f:
                self.aliases = json.load(f)
            logger.info(f"Loaded {len(self.aliases)} user aliases")
        except Exception as e:
            logger.error(f"Error loading aliases: {e}")
            self.aliases = {}

    def _save(self):
        """Save aliases to storage."""
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(self.aliases, f, indent=2, ensure_ascii=False)
            logger.debug(f"Saved {len(self.aliases)} aliases")
        except Exception as e:
            logger.error(f"Error saving aliases: {e}")

    def learn_alias(
        self,
        alias: str,
        canonical: str,
        confidence: float = 1.0,
        source: str = "manual"
    ) -> bool:
        """Learn a new alias or update existing one.

        Args:
            alias: Short form (e.g., "yt")
            canonical: Full form (e.g., "youtube")
            confidence: Confidence score (0.0-1.0)
            source: How it was learned (manual, auto, correction)

        Returns:
            True if learned/updated, False if rejected
        """
        alias_lower = alias.lower().strip()
        canonical_lower = canonical.lower().strip()

        # Validation
        if not alias_lower or not canonical_lower:
            logger.warning("Cannot learn empty alias")
            return False

        if alias_lower == canonical_lower:
            logger.debug("Alias same as canonical, skipping")
            return False

        # Check if alias already exists
        if alias_lower in self.aliases:
            existing = self.aliases[alias_lower]
            # Update if higher confidence or manual override
            if source == "manual" or confidence > existing.get("confidence", 0):
                existing["canonical"] = canonical_lower
                existing["confidence"] = confidence
                existing["updated_at"] = datetime.now().isoformat()
                existing["usage_count"] = existing.get("usage_count", 0)
                logger.info(f"Updated alias: {alias_lower} → {canonical_lower}")
            else:
                # Just increment usage
                existing["usage_count"] = existing.get("usage_count", 0) + 1
                existing["last_used"] = datetime.now().isoformat()
        else:
            # Create new alias
            self.aliases[alias_lower] = {
                "canonical": canonical_lower,
                "confidence": confidence,
                "source": source,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "usage_count": 1,
                "last_used": datetime.now().isoformat()
            }
            logger.info(f"Learned new alias: {alias_lower} → {canonical_lower}")

        self._save()
        return True

    def resolve_alias(self, query: str) -> str:
        """Resolve alias to canonical form.

        Args:
            query: User query (may contain alias)

        Returns:
            Resolved query (or original if no alias found)
        """
        query_lower = query.lower().strip()

        # Direct match
        if query_lower in self.aliases:
            canonical = self.aliases[query_lower]["canonical"]
            # Update usage stats
            self.aliases[query_lower]["usage_count"] += 1
            self.aliases[query_lower]["last_used"] = datetime.now().isoformat()
            self._save()
            logger.debug(f"Resolved alias: {query} → {canonical}")
            return canonical

        # Check if query starts with alias (e.g., "yt music" → "youtube music")
        words = query_lower.split()
        if words and words[0] in self.aliases:
            canonical = self.aliases[words[0]]["canonical"]
            resolved = canonical + " " + " ".join(words[1:])
            # Update usage stats
            self.aliases[words[0]]["usage_count"] += 1
            self.aliases[words[0]]["last_used"] = datetime.now().isoformat()
            self._save()
            logger.debug(f"Resolved partial alias: {query} → {resolved}")
            return resolved

        return query

    def suggest_alias(self, query: str, threshold: float = 0.7) -> tuple[str, str, float] | None:
        """Suggest possible alias match using fuzzy matching.

        Args:
            query: User query
            threshold: Minimum similarity (0.0-1.0)

        Returns:
            Tuple of (alias, canonical, similarity) or None
        """
        query_lower = query.lower().strip()
        best_match = None
        best_score = 0.0

        for alias, data in self.aliases.items():
            # Check similarity with alias
            alias_sim = SequenceMatcher(None, query_lower, alias).ratio()
            # Check similarity with canonical
            canonical_sim = SequenceMatcher(None, query_lower, data["canonical"]).ratio()

            score = max(alias_sim, canonical_sim)
            if score > best_score and score >= threshold:
                best_score = score
                best_match = (alias, data["canonical"], score)

        if best_match:
            logger.debug(f"Suggested alias: {query} → {best_match[1]} (score: {best_match[2]:.2f})")

        return best_match

    def get_all_aliases(self) -> dict[str, dict]:
        """Get all registered aliases.

        Returns:
            Dict of all aliases with metadata
        """
        return self.aliases.copy()

    def remove_alias(self, alias: str) -> bool:
        """Remove an alias.

        Args:
            alias: Alias to remove

        Returns:
            True if removed, False if not found
        """
        alias_lower = alias.lower().strip()
        if alias_lower in self.aliases:
            del self.aliases[alias_lower]
            self._save()
            logger.info(f"Removed alias: {alias_lower}")
            return True
        return False

    def get_stats(self) -> dict:
        """Get registry statistics.

        Returns:
            Statistics dict
        """
        if not self.aliases:
            return {
                "total_aliases": 0,
                "most_used": None,
                "recently_added": None
            }

        # Most used
        most_used = max(
            self.aliases.items(),
            key=lambda x: x[1].get("usage_count", 0)
        )

        # Recently added
        recently_added = max(
            self.aliases.items(),
            key=lambda x: x[1].get("created_at", "")
        )

        return {
            "total_aliases": len(self.aliases),
            "most_used": {
                "alias": most_used[0],
                "canonical": most_used[1]["canonical"],
                "usage_count": most_used[1].get("usage_count", 0)
            },
            "recently_added": {
                "alias": recently_added[0],
                "canonical": recently_added[1]["canonical"],
                "created_at": recently_added[1].get("created_at")
            }
        }
