"""Text analyzer for preprocessing documents (Elasticsearch-inspired).

Provides configurable text analysis pipeline similar to Elasticsearch analyzers:
- Character filters: Clean/transform characters before tokenization
- Tokenizer: Split text into terms (not used for embeddings, but useful for stats)
- Token filters: Normalize, stem, remove stopwords

Note: For semantic search with embeddings, most normalization is handled by
the neural model. This analyzer is mainly for:
1. Preprocessing before chunking
2. Keyword extraction
3. Statistics and debugging
"""
import logging
import re
import unicodedata
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class AnalyzerConfig:
    """Configuration for text analyzer."""

    # Character filters
    remove_html: bool = True
    normalize_unicode: bool = True  # NFD normalization
    remove_accents: bool = False  # For Spanish: False (keep tildes)

    # Text cleaning
    lowercase: bool = True
    remove_urls: bool = True
    remove_emails: bool = True
    remove_extra_whitespace: bool = True

    # Token filters (mainly for stats, not embedding)
    min_token_length: int = 2
    max_token_length: int = 50
    remove_numbers: bool = False
    remove_punctuation: bool = False

    # Language-specific
    language: str = "es"  # For future stemming support
    remove_stopwords: bool = False  # Usually False for embeddings


class TextAnalyzer:
    """Configurable text analyzer for RAG preprocessing.

    Similar to Elasticsearch analyzer chain:
        Input -> Char Filters -> Tokenizer -> Token Filters -> Output
    """

    def __init__(self, config: AnalyzerConfig = None):
        """Initialize analyzer with configuration.

        Args:
            config: Analyzer configuration (uses defaults if None)
        """
        self.config = config or AnalyzerConfig()
        self.stopwords = self._load_stopwords() if self.config.remove_stopwords else set()

    def analyze(self, text: str) -> str:
        """Apply full analysis pipeline to text.

        Args:
            text: Raw input text

        Returns:
            Analyzed text ready for chunking/embedding
        """
        if not text:
            return ""

        # Character filters
        if self.config.remove_html:
            text = self._remove_html(text)

        if self.config.remove_urls:
            text = self._remove_urls(text)

        if self.config.remove_emails:
            text = self._remove_emails(text)

        if self.config.normalize_unicode:
            text = self._normalize_unicode(text)

        if self.config.remove_accents:
            text = self._remove_accents(text)

        # Text normalization
        if self.config.lowercase:
            text = text.lower()

        if self.config.remove_extra_whitespace:
            text = self._remove_extra_whitespace(text)

        return text

    def tokenize(self, text: str) -> list[str]:
        """Tokenize text into terms (for stats, not embedding).

        Similar to Elasticsearch standard tokenizer.

        Args:
            text: Text to tokenize

        Returns:
            List of tokens
        """
        # Simple whitespace + punctuation tokenization
        tokens = re.findall(r'\b\w+\b', text.lower())

        # Apply token filters
        filtered_tokens = []
        for token in tokens:
            # Length filter
            if len(token) < self.config.min_token_length:
                continue
            if len(token) > self.config.max_token_length:
                continue

            # Number filter
            if self.config.remove_numbers and token.isdigit():
                continue

            # Stopword filter
            if self.config.remove_stopwords and token in self.stopwords:
                continue

            filtered_tokens.append(token)

        return filtered_tokens

    # Character filters
    def _remove_html(self, text: str) -> str:
        """Remove HTML tags (char filter)."""
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', ' ', text)
        # Decode common HTML entities
        html_entities = {
            '&nbsp;': ' ',
            '&lt;': '<',
            '&gt;': '>',
            '&amp;': '&',
            '&quot;': '"',
            '&#39;': "'",
            '&mdash;': '—',
            '&ndash;': '–'
        }
        for entity, char in html_entities.items():
            text = text.replace(entity, char)
        return text

    def _remove_urls(self, text: str) -> str:
        """Remove URLs (char filter)."""
        # Match http(s):// URLs
        text = re.sub(r'https?://\S+', ' [URL] ', text)
        # Match www. URLs
        text = re.sub(r'www\.\S+', ' [URL] ', text)
        return text

    def _remove_emails(self, text: str) -> str:
        """Remove email addresses (char filter)."""
        text = re.sub(r'\S+@\S+\.\S+', ' [EMAIL] ', text)
        return text

    def _normalize_unicode(self, text: str) -> str:
        """Normalize Unicode to NFD form (char filter).

        Useful for consistent text representation.
        """
        return unicodedata.normalize('NFD', text)

    def _remove_accents(self, text: str) -> str:
        """Remove accents/diacritics (char filter).

        Note: For Spanish, usually keep accents. Only remove if needed for
        ASCII-only systems.
        """
        nfd = unicodedata.normalize('NFD', text)
        return ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')

    def _remove_extra_whitespace(self, text: str) -> str:
        """Collapse multiple whitespaces to single space."""
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _load_stopwords(self) -> set[str]:
        """Load stopwords for configured language.

        Returns common Spanish stopwords. For production, use a proper
        stopword list library.
        """
        if self.config.language == "es":
            return {
                'el', 'la', 'de', 'que', 'y', 'a', 'en', 'un', 'ser', 'se',
                'no', 'haber', 'por', 'con', 'su', 'para', 'como', 'estar',
                'tener', 'le', 'lo', 'todo', 'pero', 'más', 'hacer', 'o',
                'poder', 'decir', 'este', 'ir', 'otro', 'ese', 'la', 'si',
                'me', 'ya', 'ver', 'porque', 'dar', 'cuando', 'él', 'muy',
                'sin', 'vez', 'mucho', 'saber', 'qué', 'sobre', 'mi', 'alguno',
                'mismo', 'yo', 'también', 'hasta', 'año', 'dos', 'querer',
                'entre', 'así', 'primero', 'desde', 'grande', 'eso', 'ni',
                'nos', 'llegar', 'pasar', 'tiempo', 'ella', 'sí', 'día',
                'uno', 'bien', 'poco', 'deber', 'entonces', 'poner', 'cosa',
                'tanto', 'hombre', 'parecer', 'nuestro', 'tan', 'donde',
                'ahora', 'parte', 'después', 'vida', 'quedar', 'siempre'
            }
        elif self.config.language == "en":
            return {
                'the', 'be', 'to', 'of', 'and', 'a', 'in', 'that', 'have',
                'i', 'it', 'for', 'not', 'on', 'with', 'he', 'as', 'you',
                'do', 'at', 'this', 'but', 'his', 'by', 'from', 'they',
                'we', 'say', 'her', 'she', 'or', 'an', 'will', 'my', 'one',
                'all', 'would', 'there', 'their', 'what', 'so', 'up', 'out',
                'if', 'about', 'who', 'get', 'which', 'go', 'me', 'when',
                'make', 'can', 'like', 'time', 'no', 'just', 'him', 'know',
                'take', 'people', 'into', 'year', 'your', 'good', 'some',
                'could', 'them', 'see', 'other', 'than', 'then', 'now',
                'look', 'only', 'come', 'its', 'over', 'think', 'also',
                'back', 'after', 'use', 'two', 'how', 'our', 'work', 'first',
                'well', 'way', 'even', 'new', 'want', 'because', 'any',
                'these', 'give', 'day', 'most', 'us'
            }
        else:
            return set()

    def get_stats(self, text: str) -> dict:
        """Get analysis statistics for text.

        Useful for debugging and understanding document structure.

        Args:
            text: Text to analyze

        Returns:
            Dict with statistics:
                - char_count: Total characters
                - word_count: Total words
                - token_count: Unique tokens
                - avg_word_length: Average word length
                - stopword_ratio: Percentage of stopwords
        """
        tokens = self.tokenize(text)
        unique_tokens = set(tokens)

        stopwords_in_text = [t for t in tokens if t in self.stopwords]

        return {
            'char_count': len(text),
            'word_count': len(tokens),
            'unique_tokens': len(unique_tokens),
            'avg_word_length': sum(len(t) for t in tokens) / len(tokens) if tokens else 0,
            'stopword_count': len(stopwords_in_text),
            'stopword_ratio': len(stopwords_in_text) / len(tokens) if tokens else 0,
            'tokens_sample': tokens[:20]  # First 20 tokens
        }


# Preset analyzers (similar to Elasticsearch built-in analyzers)
def get_standard_analyzer() -> TextAnalyzer:
    """Standard analyzer (default).

    Good for general-purpose text in any language.
    """
    config = AnalyzerConfig(
        remove_html=True,
        normalize_unicode=True,
        remove_accents=False,
        lowercase=True,
        remove_urls=True,
        remove_emails=True,
        remove_stopwords=False  # Let the embedding model handle this
    )
    return TextAnalyzer(config)


def get_code_analyzer() -> TextAnalyzer:
    """Code analyzer for programming languages.

    Preserves case, URLs (documentation links), special characters.
    """
    config = AnalyzerConfig(
        remove_html=False,  # Keep code comments with HTML
        normalize_unicode=True,
        remove_accents=False,
        lowercase=False,  # Keep case for code
        remove_urls=False,  # Keep doc URLs
        remove_emails=False,
        remove_punctuation=False  # Keep syntax
    )
    return TextAnalyzer(config)


def get_minimal_analyzer() -> TextAnalyzer:
    """Minimal analyzer (almost no preprocessing).

    Use when you want the embedding model to see raw text.
    """
    config = AnalyzerConfig(
        remove_html=False,
        normalize_unicode=False,
        remove_accents=False,
        lowercase=False,
        remove_urls=False,
        remove_emails=False,
        remove_stopwords=False
    )
    return TextAnalyzer(config)
