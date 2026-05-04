"""Wake Word Detection - Continuous background listener for activation keyword.

Supports two engines:
1. **Porcupine** (recommended) - Offline, lightweight, industry-standard
   - Requires free AccessKey from https://console.picovoice.ai/
   - Built-in wake words: "jarvis", "computer", "alexa", "hey google", etc.
   - CPU usage: ~1-2%

2. **Vosk** (fallback) - 100% offline, no registration required
   - Uses small Vosk model for keyword spotting
   - CPU usage: ~5-10%
   - Requires vosk-model-small-es-0.42 or similar

Usage::

    # With Porcupine (recommended)
    wake = WakeWordDetector(
        engine="porcupine",
        access_key="YOUR_ACCESS_KEY",
        keywords=["jarvis"]
    )

    # With Vosk (fallback)
    wake = WakeWordDetector(
        engine="vosk",
        model_path="models/vosk-model-small-es-0.42",
        keywords=["jarvis"]
    )

    # Start listening (blocking)
    wake.start_listening(callback=lambda: print("Wake word detected!"))

    # Or run in background thread
    wake.start_background()
    # ... do other stuff ...
    wake.stop_background()
"""
from __future__ import annotations

import logging
import struct
import threading
import time
from dataclasses import dataclass
from typing import Callable

logger = logging.getLogger(__name__)

try:
    import pyaudio
    _PYAUDIO_AVAILABLE = True
except ImportError:
    _PYAUDIO_AVAILABLE = False
    logger.warning("pyaudio not available: pip install pyaudio")

try:
    import pvporcupine
    _PORCUPINE_AVAILABLE = True
except ImportError:
    _PORCUPINE_AVAILABLE = False
    logger.debug("pvporcupine not available: pip install pvporcupine")

try:
    from vosk import Model as VoskModel, KaldiRecognizer
    _VOSK_AVAILABLE = True
except ImportError:
    _VOSK_AVAILABLE = False
    logger.debug("vosk not available: pip install vosk")


@dataclass
class WakeWordConfig:
    """Configuration for wake word detection."""
    engine: str = "porcupine"  # "porcupine" | "vosk"
    access_key: str | None = None  # Required for Porcupine
    keywords: list[str] = None  # ["jarvis", "computer", ...]
    sensitivity: float = 0.5  # 0.0 (less sensitive) to 1.0 (more sensitive)
    model_path: str | None = None  # Required for Vosk
    sample_rate: int = 16000
    frame_length: int = 512

    def __post_init__(self):
        if self.keywords is None:
            self.keywords = ["jarvis"]


class WakeWordDetector:
    """Background wake word detector with multiple engine support."""

    def __init__(
        self,
        engine: str = "porcupine",
        access_key: str | None = None,
        keywords: list[str] | None = None,
        sensitivity: float = 0.5,
        model_path: str | None = None,
    ):
        """Initialize wake word detector.

        Args:
            engine: "porcupine" (recommended) or "vosk"
            access_key: Porcupine access key (get free at console.picovoice.ai)
            keywords: List of wake words (e.g., ["jarvis", "computer"])
            sensitivity: Detection sensitivity 0.0-1.0 (default: 0.5)
            model_path: Path to Vosk model (required if engine="vosk")
        """
        if not _PYAUDIO_AVAILABLE:
            raise ImportError("pyaudio required: pip install pyaudio")

        self.config = WakeWordConfig(
            engine=engine,
            access_key=access_key,
            keywords=keywords or ["jarvis"],
            sensitivity=sensitivity,
            model_path=model_path,
        )

        self._audio = pyaudio.PyAudio()
        self._stream = None
        self._porcupine = None
        self._vosk_model = None
        self._vosk_rec = None
        self._running = False
        self._thread = None
        self._callback: Callable[[], None] | None = None

        # Initialize engine
        self._init_engine()

    def _init_engine(self):
        """Initialize the selected wake word engine."""
        if self.config.engine == "porcupine":
            self._init_porcupine()
        elif self.config.engine == "vosk":
            self._init_vosk()
        else:
            raise ValueError(f"Unknown engine: {self.config.engine}")

    def _init_porcupine(self):
        """Initialize Porcupine wake word engine."""
        if not _PORCUPINE_AVAILABLE:
            raise ImportError("pvporcupine required: pip install pvporcupine")

        if not self.config.access_key:
            raise ValueError(
                "Porcupine requires access_key. Get free key at:\n"
                "https://console.picovoice.ai/"
            )

        # Built-in keywords: jarvis, alexa, americano, blueberry, bumblebee,
        # computer, grapefruit, grasshopper, hey google, hey siri, jarvis,
        # ok google, picovoice, porcupine, terminator
        self._porcupine = pvporcupine.create(
            access_key=self.config.access_key,
            keywords=self.config.keywords,
            sensitivities=[self.config.sensitivity] * len(self.config.keywords),
        )

        self.config.sample_rate = self._porcupine.sample_rate
        self.config.frame_length = self._porcupine.frame_length

        logger.info(
            "Porcupine initialized: keywords=%s, sensitivity=%.2f",
            self.config.keywords,
            self.config.sensitivity,
        )

    def _init_vosk(self):
        """Initialize Vosk-based wake word detection."""
        if not _VOSK_AVAILABLE:
            raise ImportError("vosk required: pip install vosk")

        if not self.config.model_path:
            raise ValueError("Vosk engine requires model_path")

        self._vosk_model = VoskModel(self.config.model_path)
        self._vosk_rec = KaldiRecognizer(self._vosk_model, self.config.sample_rate)
        self._vosk_rec.SetWords(True)

        logger.info(
            "Vosk initialized: keywords=%s, model=%s",
            self.config.keywords,
            self.config.model_path,
        )

    def start_listening(self, callback: Callable[[], None]):
        """Start listening for wake word (blocking).

        Args:
            callback: Function to call when wake word is detected
        """
        self._callback = callback
        self._running = True

        # Open audio stream
        self._stream = self._audio.open(
            rate=self.config.sample_rate,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=self.config.frame_length,
        )

        logger.info("Wake word detection started (blocking mode)")

        try:
            while self._running:
                try:
                    if self.config.engine == "porcupine":
                        self._process_porcupine_frame()
                    elif self.config.engine == "vosk":
                        self._process_vosk_frame()
                except Exception as e:
                    logger.error("Frame processing error: %s", e)
                    # Continue listening despite errors
                    time.sleep(0.1)
                    continue
        finally:
            self._cleanup()

    def start_background(self, callback: Callable[[], None]):
        """Start listening in background thread.

        Args:
            callback: Function to call when wake word is detected
        """
        if self._thread and self._thread.is_alive():
            logger.warning("Background listener already running")
            return

        self._thread = threading.Thread(
            target=self.start_listening,
            args=(callback,),
            daemon=True,
        )
        self._thread.start()
        logger.info("Wake word detection started (background mode)")

    def stop_background(self):
        """Stop background listener."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        logger.info("Wake word detection stopped")

    def _process_porcupine_frame(self):
        """Process one audio frame with Porcupine."""
        pcm = self._stream.read(self.config.frame_length, exception_on_overflow=False)
        pcm = struct.unpack_from("h" * self.config.frame_length, pcm)

        keyword_index = self._porcupine.process(pcm)

        if keyword_index >= 0:
            detected_keyword = self.config.keywords[keyword_index]
            logger.info("Wake word detected: %s", detected_keyword)
            if self._callback:
                self._callback()

    def _process_vosk_frame(self):
        """Process one audio frame with Vosk."""
        data = self._stream.read(self.config.frame_length, exception_on_overflow=False)

        if self._vosk_rec.AcceptWaveform(data):
            result = self._vosk_rec.Result()
            import json
            text = json.loads(result).get("text", "").lower()

            # Check if any keyword is in the transcribed text
            for keyword in self.config.keywords:
                if keyword.lower() in text:
                    logger.info("Wake word detected: %s (from: %s)", keyword, text)
                    if self._callback:
                        self._callback()
                    break

    def _cleanup(self):
        """Cleanup resources."""
        if self._stream:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception as e:
                logger.debug("Error closing audio stream: %s", e)
            finally:
                self._stream = None

        if self._porcupine:
            try:
                self._porcupine.delete()
            except Exception as e:
                logger.debug("Error deleting Porcupine: %s", e)
            finally:
                self._porcupine = None

        # Release Vosk resources
        if self._vosk_rec:
            self._vosk_rec = None
        if self._vosk_model:
            self._vosk_model = None

    def __del__(self):
        """Cleanup on destruction."""
        self._cleanup()
        if self._audio:
            self._audio.terminate()

    @staticmethod
    def list_available_keywords() -> dict[str, list[str]]:
        """List built-in wake words for each engine.

        Returns:
            Dict mapping engine name to list of available keywords
        """
        keywords = {}

        if _PORCUPINE_AVAILABLE:
            keywords["porcupine"] = [
                "alexa", "americano", "blueberry", "bumblebee", "computer",
                "grapefruit", "grasshopper", "hey google", "hey siri",
                "jarvis", "ok google", "picovoice", "porcupine", "terminator",
            ]

        if _VOSK_AVAILABLE:
            keywords["vosk"] = ["(custom - any word in model vocabulary)"]

        return keywords
