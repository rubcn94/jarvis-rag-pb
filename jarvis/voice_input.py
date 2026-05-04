"""Voice Input Layer - STT with multiple backend support.

Supports:
- Whisper (offline, high quality)
- Google Speech Recognition (online, fast)
- Windows Speech Recognition (native)
"""
import logging
import queue
import threading
from collections.abc import Callable
from enum import Enum

import numpy as np

logger = logging.getLogger(__name__)


class STTBackend(Enum):
    """Speech-to-Text backend options."""
    WHISPER = "whisper"           # Offline, high quality
    GOOGLE = "google"             # Online, fast
    WINDOWS = "windows"           # Native Windows Speech
    SPHINX = "sphinx"             # Offline, lower quality


class VoiceInput:
    """Multi-backend Speech-to-Text engine.

    Supports multiple STT backends with automatic fallback:
    1. Whisper (offline, best quality)
    2. Google Speech Recognition (online, fast)
    3. Windows Speech Recognition (native)
    4. CMU Sphinx (offline fallback)
    """

    def __init__(
        self,
        backend: STTBackend = STTBackend.WHISPER,
        model: str = "base",
        language: str = "es",
        device: str = "cpu",
        bilingual: bool = True
    ):
        """
        Initialize voice input.

        Args:
            backend: STT backend to use
            model: Model size for Whisper (tiny, base, small, medium, large)
            language: Primary language code (es, en, etc.)
            device: 'cpu' or 'cuda' (for Whisper)
            bilingual: Enable bilingual support (ES+EN) for Google backend
        """
        self.backend = backend
        self.model_name = model
        self.language = language
        self.device = device
        self.bilingual = bilingual
        self.model = None
        self.recognizer = None
        self.is_listening = False
        self.audio_queue = queue.Queue()

        # For bilingual support with Google backend
        if bilingual and backend == STTBackend.GOOGLE:
            # Google accepts comma-separated language codes
            self.language = "es-ES,en-US"
            logger.info(f"Initializing VoiceInput: {backend.value} (bilingual: ES+EN)")
        else:
            logger.info(f"Initializing VoiceInput: {backend.value} ({language})")

    def load_model(self):
        """Lazy load STT backend."""
        if self.backend == STTBackend.WHISPER:
            self._load_whisper()
        elif self.backend in [STTBackend.GOOGLE, STTBackend.WINDOWS, STTBackend.SPHINX]:
            self._load_speech_recognition()
        else:
            raise ValueError(f"Unknown backend: {self.backend}")

    def _load_whisper(self):
        """Load Whisper model."""
        if self.model is not None:
            return

        try:
            import whisper
            self.model = whisper.load_model(self.model_name, device=self.device)
            logger.info(f"Whisper model loaded: {self.model_name}")
        except ImportError:
            logger.error("whisper not installed. Install with: pip install openai-whisper")
            raise
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise

    def _load_speech_recognition(self):
        """Load SpeechRecognition library."""
        if self.recognizer is not None:
            return

        try:
            import speech_recognition as sr
            self.recognizer = sr.Recognizer()
            logger.info(f"SpeechRecognition loaded: {self.backend.value}")
        except ImportError:
            logger.error("SpeechRecognition not installed. Install with: pip install SpeechRecognition")
            raise
        except Exception as e:
            logger.error(f"Failed to load SpeechRecognition: {e}")
            raise

    def transcribe_file(self, audio_path: str) -> str | None:
        """
        Transcribe audio file.

        Args:
            audio_path: Path to audio file

        Returns:
            Transcribed text or None
        """
        self.load_model()

        try:
            # For bilingual support, let Whisper auto-detect language
            transcribe_params = {
                "fp16": False  # CPU doesn't support fp16
            }

            # Only set language if not bilingual, otherwise Whisper will auto-detect
            if not self.bilingual or self.language not in ["es-ES,en-US"]:
                # Extract first language code if comma-separated
                lang_code = self.language.split(',')[0].split('-')[0]
                transcribe_params["language"] = lang_code

            result = self.model.transcribe(audio_path, **transcribe_params)
            text = result["text"].strip()
            detected_lang = result.get("language", "unknown")
            logger.info(f"Transcribed ({detected_lang}): {text}")
            return text
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return None

    def transcribe_audio_data(self, audio_data: np.ndarray, sample_rate: int = 16000) -> str | None:
        """
        Transcribe audio numpy array.

        Args:
            audio_data: Audio data as numpy array
            sample_rate: Sample rate (Whisper expects 16kHz)

        Returns:
            Transcribed text or None
        """
        self.load_model()

        try:
            # Whisper expects float32 between -1 and 1
            if audio_data.dtype != np.float32:
                audio_data = audio_data.astype(np.float32)

            if audio_data.max() > 1.0:
                audio_data = audio_data / 32768.0  # int16 to float32

            # For bilingual support, let Whisper auto-detect language
            transcribe_params = {
                "fp16": False
            }

            # Only set language if not bilingual, otherwise Whisper will auto-detect
            if not self.bilingual or self.language not in ["es-ES,en-US"]:
                # Extract first language code if comma-separated
                lang_code = self.language.split(',')[0].split('-')[0]
                transcribe_params["language"] = lang_code

            result = self.model.transcribe(audio_data, **transcribe_params)
            text = result["text"].strip()
            detected_lang = result.get("language", "unknown")
            logger.debug(f"Transcribed ({detected_lang}): {text}")
            return text
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return None

    def transcribe_with_recognizer(self, audio_source) -> str | None:
        """
        Transcribe using SpeechRecognition library.

        Args:
            audio_source: AudioSource from speech_recognition

        Returns:
            Transcribed text or None
        """
        self._load_speech_recognition()

        try:
            import speech_recognition as sr

            logger.info("Listening with microphone...")
            with audio_source as source:
                # Adjust for ambient noise
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=10)

            logger.info("Transcribing...")

            # Use appropriate backend
            if self.backend == STTBackend.GOOGLE:
                text = self.recognizer.recognize_google(audio, language=self.language)
            elif self.backend == STTBackend.WINDOWS:
                text = self.recognizer.recognize_whisper(audio, language=self.language)
            elif self.backend == STTBackend.SPHINX:
                text = self.recognizer.recognize_sphinx(audio, language=self.language)
            else:
                raise ValueError(f"Unknown recognizer backend: {self.backend}")

            logger.info(f"Transcribed: {text}")
            return text.strip()

        except sr.UnknownValueError:
            logger.warning("Could not understand audio")
            return None
        except sr.RequestError as e:
            logger.error(f"Recognition service error: {e}")
            return None
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return None

    def listen_once(self, duration: int = 5, sample_rate: int = 16000) -> str | None:
        """
        Listen for audio input and transcribe.

        Args:
            duration: Recording duration in seconds
            sample_rate: Sample rate

        Returns:
            Transcribed text or None
        """
        self.load_model()

        # Use SpeechRecognition library for non-Whisper backends
        if self.backend != STTBackend.WHISPER:
            try:
                import speech_recognition as sr
                with sr.Microphone() as source:
                    return self.transcribe_with_recognizer(source)
            except ImportError:
                logger.error("SpeechRecognition not installed")
                return None
            except Exception as e:
                logger.error(f"Microphone error: {e}")
                return None

        # Use Whisper with sounddevice
        try:
            import sounddevice as sd

            logger.info(f"Recording for {duration} seconds...")
            audio_data = sd.rec(
                int(duration * sample_rate),
                samplerate=sample_rate,
                channels=1,
                dtype=np.float32
            )
            sd.wait()  # Wait for recording to finish

            logger.info("Recording complete, transcribing...")
            return self.transcribe_audio_data(audio_data.flatten(), sample_rate)

        except ImportError:
            logger.error("sounddevice not installed. Install with: pip install sounddevice")
            return None
        except Exception as e:
            logger.error(f"Recording failed: {e}")
            return None

    def start_continuous_listening(self, callback: Callable[[str], None], chunk_duration: int = 5):
        """
        Start continuous listening in background thread.

        Args:
            callback: Function to call with transcribed text
            chunk_duration: Duration of each recording chunk in seconds
        """
        if self.is_listening:
            logger.warning("Already listening")
            return

        self.is_listening = True

        def listen_loop():
            logger.info("Started continuous listening")
            while self.is_listening:
                text = self.listen_once(duration=chunk_duration)
                if text and text.strip():
                    callback(text)

        thread = threading.Thread(target=listen_loop, daemon=True)
        thread.start()
        logger.info("Continuous listening thread started")

    def stop_listening(self):
        """Stop continuous listening."""
        self.is_listening = False
        logger.info("Stopped continuous listening")


class WakeWordDetector:
    """Advanced wake word detection with fuzzy matching."""

    def __init__(
        self,
        wake_words: list[str] = None,
        threshold: float = 0.6,
        use_phonetic: bool = False
    ):
        """
        Initialize wake word detector.

        Args:
            wake_words: List of wake words to detect (default: ['jarvis'])
            threshold: Similarity threshold (0-1)
            use_phonetic: Use phonetic matching (requires metaphone)
        """
        self.wake_words = [w.lower() for w in (wake_words or ['jarvis'])]
        self.threshold = threshold
        self.use_phonetic = use_phonetic
        self.phonetic_codes = {}

        if use_phonetic:
            try:
                import metaphone
                self.phonetic_codes = {
                    word: metaphone.doublemetaphone(word)[0]
                    for word in self.wake_words
                }
                logger.info("Phonetic matching enabled")
            except ImportError:
                logger.warning("metaphone not installed, phonetic matching disabled")
                self.use_phonetic = False

    def detect(self, text: str) -> tuple[bool, str | None]:
        """
        Detect wake word in text.

        Args:
            text: Transcribed text

        Returns:
            Tuple of (detected, matched_word)
        """
        text_lower = text.lower().strip()

        # 1. Exact match
        for wake_word in self.wake_words:
            if wake_word in text_lower:
                logger.info(f"Wake word detected (exact): {wake_word}")
                return True, wake_word

        # 2. Word-level match
        text_words = text_lower.split()
        for wake_word in self.wake_words:
            if wake_word in text_words:
                logger.info(f"Wake word detected (word): {wake_word}")
                return True, wake_word

        # 3. Fuzzy match using Levenshtein distance
        for wake_word in self.wake_words:
            # Check each word in text
            for word in text_words:
                similarity = self._levenshtein_similarity(word, wake_word)
                if similarity >= self.threshold:
                    logger.info(f"Wake word detected (fuzzy): {word} ~ {wake_word} ({similarity:.2f})")
                    return True, wake_word

        # 4. Phonetic match (if enabled)
        if self.use_phonetic:
            try:
                import metaphone
                for word in text_words:
                    word_phonetic = metaphone.doublemetaphone(word)[0]
                    for wake_word, wake_phonetic in self.phonetic_codes.items():
                        if word_phonetic == wake_phonetic:
                            logger.info(f"Wake word detected (phonetic): {word} ~ {wake_word}")
                            return True, wake_word
            except Exception as e:
                logger.debug(f"Phonetic matching error: {e}")

        return False, None

    def _levenshtein_similarity(self, s1: str, s2: str) -> float:
        """Calculate Levenshtein similarity (0-1)."""
        if not s1 or not s2:
            return 0.0

        # Levenshtein distance
        if len(s1) < len(s2):
            s1, s2 = s2, s1

        distances = range(len(s2) + 1)
        for i1, c1 in enumerate(s1):
            new_distances = [i1 + 1]
            for i2, c2 in enumerate(s2):
                if c1 == c2:
                    new_distances.append(distances[i2])
                else:
                    new_distances.append(1 + min((distances[i2], distances[i2 + 1], new_distances[-1])))
            distances = new_distances

        # Convert distance to similarity
        max_len = max(len(s1), len(s2))
        distance = distances[-1]
        similarity = 1.0 - (distance / max_len)

        return similarity
