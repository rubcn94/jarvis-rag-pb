"""Multi-lingual voice detection and recognition for JARVIS."""

import logging
from enum import Enum

logger = logging.getLogger(__name__)

# Optional dependencies
try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False
    logger.warning("speech_recognition not available")


class Language(Enum):
    """Supported languages for voice recognition."""
    ENGLISH = ("en-US", "English")
    SPANISH = ("es-ES", "Español")
    FRENCH = ("fr-FR", "Français")
    GERMAN = ("de-DE", "Deutsch")
    ITALIAN = ("it-IT", "Italiano")
    PORTUGUESE = ("pt-PT", "Português")
    CHINESE = ("zh-CN", "中文")
    JAPANESE = ("ja-JP", "日本語")
    KOREAN = ("ko-KR", "한국어")
    RUSSIAN = ("ru-RU", "Русский")

    def __init__(self, code: str, name: str):
        self.code = code
        self.language_name = name


class MultilingualVoiceInput:
    """Voice input with multi-language support."""

    # Wake words in different languages
    WAKE_WORDS = {
        Language.ENGLISH: ["jarvis", "hey jarvis"],
        Language.SPANISH: ["jarvis", "oye jarvis", "hola jarvis"],
        Language.FRENCH: ["jarvis", "salut jarvis"],
        Language.GERMAN: ["jarvis", "hallo jarvis"],
        Language.ITALIAN: ["jarvis", "ciao jarvis"],
        Language.PORTUGUESE: ["jarvis", "olá jarvis"],
        Language.CHINESE: ["jarvis", "贾维斯"],
        Language.JAPANESE: ["jarvis", "ジャーヴィス"],
        Language.KOREAN: ["jarvis", "자비스"],
        Language.RUSSIAN: ["jarvis", "джарвис"]
    }

    def __init__(
        self,
        primary_language: Language = Language.ENGLISH,
        fallback_languages: list[Language] | None = None,
        auto_detect: bool = True
    ):
        """
        Initialize multilingual voice input.

        Args:
            primary_language: Primary language for recognition
            fallback_languages: Fallback languages to try
            auto_detect: Auto-detect language from speech
        """
        if not SR_AVAILABLE:
            raise ImportError("speech_recognition required. Install with: pip install SpeechRecognition")

        self.primary_language = primary_language
        self.fallback_languages = fallback_languages or [Language.ENGLISH, Language.SPANISH]
        self.auto_detect = auto_detect
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()

        # Calibrate for ambient noise
        with self.microphone as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=1)

    def listen(self, timeout: int = 5) -> str | None:
        """
        Listen for voice input.

        Args:
            timeout: Timeout in seconds

        Returns:
            Recognized text or None
        """
        try:
            with self.microphone as source:
                logger.info(f"Listening ({self.primary_language.language_name})...")
                audio = self.recognizer.listen(source, timeout=timeout)

            # Try primary language first
            text = self._recognize_audio(audio, self.primary_language)
            if text:
                return text

            # Try fallback languages
            if self.auto_detect:
                for lang in self.fallback_languages:
                    if lang == self.primary_language:
                        continue
                    text = self._recognize_audio(audio, lang)
                    if text:
                        logger.info(f"Detected language: {lang.language_name}")
                        return text

            return None

        except sr.WaitTimeoutError:
            logger.debug("Listening timeout")
            return None
        except Exception as e:
            logger.error(f"Voice input error: {e}")
            return None

    def _recognize_audio(self, audio, language: Language) -> str | None:
        """
        Recognize audio in specific language.

        Args:
            audio: Audio data
            language: Language to use

        Returns:
            Recognized text or None
        """
        try:
            text = self.recognizer.recognize_google(audio, language=language.code)
            return text
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            logger.error(f"Recognition API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Recognition error: {e}")
            return None

    def detect_wake_word(self, text: str) -> bool:
        """
        Check if text contains wake word in any supported language.

        Args:
            text: Text to check

        Returns:
            True if wake word detected
        """
        text_lower = text.lower()

        # Check all languages
        for lang, wake_words in self.WAKE_WORDS.items():
            for wake_word in wake_words:
                if wake_word in text_lower:
                    logger.info(f"Wake word detected: '{wake_word}' ({lang.language_name})")
                    return True

        return False

    def listen_for_wake_word(self, timeout: int = 10) -> bool:
        """
        Listen for wake word in any language.

        Args:
            timeout: Timeout in seconds

        Returns:
            True if wake word detected
        """
        text = self.listen(timeout=timeout)
        if text:
            return self.detect_wake_word(text)
        return False

    def set_language(self, language: Language):
        """Change primary language."""
        self.primary_language = language
        logger.info(f"Language changed to: {language.language_name}")

    def get_supported_languages(self) -> list[str]:
        """Get list of supported languages."""
        return [lang.language_name for lang in Language]

    def get_language_info(self) -> dict[str, str]:
        """Get current language configuration."""
        return {
            "primary": self.primary_language.language_name,
            "primary_code": self.primary_language.code,
            "fallbacks": [lang.language_name for lang in self.fallback_languages],
            "auto_detect": self.auto_detect
        }


class LanguageDetector:
    """Utility to detect language from text."""

    @staticmethod
    def detect_language(text: str) -> Language | None:
        """
        Detect language from text (simple heuristic).

        Args:
            text: Text to analyze

        Returns:
            Detected language or None
        """
        # This is a simple implementation
        # For production, use langdetect or similar library

        # Common words by language
        indicators = {
            Language.SPANISH: ["el", "la", "de", "que", "y", "es", "en", "por", "para", "con"],
            Language.FRENCH: ["le", "la", "de", "et", "est", "un", "une", "pour", "dans", "que"],
            Language.GERMAN: ["der", "die", "das", "und", "ist", "ein", "eine", "zu", "den", "mit"],
            Language.ITALIAN: ["il", "la", "di", "e", "è", "un", "una", "per", "in", "che"],
            Language.PORTUGUESE: ["o", "a", "de", "e", "é", "um", "uma", "para", "em", "que"]
        }

        text_lower = text.lower()
        scores = {lang: 0 for lang in indicators}

        for lang, words in indicators.items():
            for word in words:
                if f" {word} " in f" {text_lower} ":
                    scores[lang] += 1

        # Get language with highest score
        if max(scores.values()) > 0:
            return max(scores, key=scores.get)

        # Default to English
        return Language.ENGLISH
