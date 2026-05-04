"""Command Pattern Matcher - Normalize user commands intelligently.

Handles:
- Action verb removal: "abre youtube" → "youtube"
- Stopword removal: "busca el pdf de security+" → "pdf security+"
- Typo correction: "youtub" → "youtube"
- Multi-language: "open chrome" → "chrome"
"""

import logging
import re
from difflib import get_close_matches

logger = logging.getLogger(__name__)


class CommandPatternMatcher:
    """Normalize and match command patterns."""

    # Action verbs to strip (Spanish + English)
    ACTION_VERBS = [
        # Spanish
        r'^abre\s+',
        r'^ejecuta\s+',
        r'^lanza\s+',
        r'^abre\s+el\s+',
        r'^abre\s+la\s+',
        r'^ejecuta\s+el\s+',
        r'^busca\s+',
        r'^busca\s+el\s+',
        r'^busca\s+la\s+',
        r'^encuentra\s+',
        r'^muestra\s+',
        r'^dame\s+',
        r'^quiero\s+',
        r'^necesito\s+',
        # English
        r'^open\s+',
        r'^launch\s+',
        r'^run\s+',
        r'^execute\s+',
        r'^start\s+',
        r'^search\s+',
        r'^find\s+',
        r'^show\s+',
        r'^give\s+me\s+',
        r'^i\s+want\s+',
        r'^i\s+need\s+',
    ]

    # Stopwords to remove (common words that don't add meaning)
    STOPWORDS = {
        # Spanish
        'el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas',
        'de', 'del', 'al', 'por', 'para', 'en', 'con',
        'me', 'te', 'se', 'nos',
        # English
        'the', 'a', 'an', 'of', 'for', 'to', 'in', 'on', 'at',
        'me', 'my', 'your', 'his', 'her',
    }

    def __init__(self, known_resources: list[str] | None = None):
        """Initialize pattern matcher.

        Args:
            known_resources: List of known resource names for typo correction
        """
        self.known_resources = known_resources or []
        self._compile_patterns()

    def _compile_patterns(self):
        """Compile regex patterns for efficiency."""
        self.action_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.ACTION_VERBS]

    def normalize(self, query: str) -> str:
        """Normalize command by removing action verbs and stopwords.

        Args:
            query: Raw user query

        Returns:
            Normalized query
        """
        original = query
        normalized = query.lower().strip()

        # Step 1: Remove action verbs
        for pattern in self.action_patterns:
            match = pattern.match(normalized)
            if match:
                normalized = pattern.sub('', normalized, count=1).strip()
                logger.debug(f"Removed action verb: '{original}' → '{normalized}'")
                break  # Only remove first match

        # Step 2: Remove stopwords (but keep if it's the only word)
        words = normalized.split()
        if len(words) > 1:
            filtered_words = [w for w in words if w not in self.STOPWORDS]
            if filtered_words:  # Only apply if we still have words left
                normalized = ' '.join(filtered_words)

        # Step 3: Clean up extra whitespace
        normalized = ' '.join(normalized.split())

        if normalized != original.lower():
            logger.info(f"Normalized: '{original}' → '{normalized}'")

        return normalized

    def correct_typo(self, query: str, threshold: float = 0.6) -> str | None:
        """Correct typos using known resources.

        Args:
            query: Query to check
            threshold: Minimum similarity (0.0-1.0)

        Returns:
            Corrected query or None if no match
        """
        if not self.known_resources:
            return None

        query_lower = query.lower().strip()

        # Use difflib for fuzzy matching
        matches = get_close_matches(
            query_lower,
            self.known_resources,
            n=1,
            cutoff=threshold
        )

        if matches:
            corrected = matches[0]
            logger.info(f"Typo correction: '{query}' → '{corrected}'")
            return corrected

        return None

    def extract_intent(self, query: str) -> tuple[str | None, str]:
        """Extract action intent and target resource.

        Args:
            query: User query

        Returns:
            Tuple of (intent, resource)
            - intent: Detected action (open, search, etc.) or None
            - resource: Target resource
        """
        query_lower = query.lower().strip()

        # Check each action pattern
        for pattern in self.action_patterns:
            match = pattern.match(query_lower)
            if match:
                # Extract intent from pattern
                intent_word = pattern.pattern.replace('^', '').replace(r'\s+', '').strip()
                intent = intent_word.strip('\\')

                # Extract resource (what comes after the action verb)
                resource = pattern.sub('', query_lower, count=1).strip()

                logger.debug(f"Extracted intent: '{intent}' + resource: '{resource}'")
                return (intent, resource)

        # No action verb detected - treat whole query as resource
        return (None, query_lower)

    def is_command(self, query: str) -> bool:
        """Check if query is a command (contains action verb).

        Args:
            query: User query

        Returns:
            True if command, False if plain resource name
        """
        query_lower = query.lower().strip()
        return any(pattern.match(query_lower) for pattern in self.action_patterns)

    def update_known_resources(self, resources: list[str]):
        """Update list of known resources for typo correction.

        Args:
            resources: List of resource names
        """
        self.known_resources = [r.lower() for r in resources]
        logger.debug(f"Updated known resources: {len(self.known_resources)} items")

    def add_custom_pattern(self, pattern: str):
        r"""Add custom action verb pattern.

        Args:
            pattern: Regex pattern (e.g., r'^inicia\s+')
        """
        try:
            compiled = re.compile(pattern, re.IGNORECASE)
            self.action_patterns.append(compiled)
            logger.info(f"Added custom pattern: {pattern}")
        except re.error as e:
            logger.error(f"Invalid regex pattern: {pattern} - {e}")

    def get_normalized_variants(self, query: str) -> list[str]:
        """Get all normalized variants of a query.

        Useful for matching against multiple forms.

        Args:
            query: Original query

        Returns:
            List of normalized variants
        """
        variants = [query]

        # Add normalized version
        normalized = self.normalize(query)
        if normalized != query:
            variants.append(normalized)

        # Add typo-corrected version
        corrected = self.correct_typo(query)
        if corrected and corrected not in variants:
            variants.append(corrected)

        return variants
