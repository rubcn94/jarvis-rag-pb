"""Wake Word Detection using sounddevice (no pyaudio dependency).

Simplified version that uses sounddevice + Vosk for wake word detection.
Works on Python 3.14 without needing to compile pyaudio.

Usage::

    wake = WakeWordDetectorSD(
        model_path="models/vosk-model-small-es-0.42",
        keywords=["jarvis"]
    )

    wake.start_listening(callback=lambda: print("Wake word detected!"))
"""
from __future__ import annotations

import json
import logging
import queue
import threading
import time
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

try:
    import sounddevice as sd
    import numpy as np
    _SOUNDDEVICE_AVAILABLE = True
except ImportError:
    _SOUNDDEVICE_AVAILABLE = False
    logger.error("sounddevice required: pip install sounddevice numpy")

try:
    from vosk import Model as VoskModel, KaldiRecognizer
    _VOSK_AVAILABLE = True
except ImportError:
    _VOSK_AVAILABLE = False
    logger.error("vosk required: pip install vosk")


class WakeWordDetectorSD:
    """Wake word detector using sounddevice + Vosk."""

    def __init__(
        self,
        model_path: str | Path,
        keywords: list[str] | None = None,
        sample_rate: int = 16000,
        block_size: int = 8000,
        post_wake_buffer_seconds: float = 2.0,
    ):
        """Initialize wake word detector.

        Args:
            model_path: Path to Vosk model directory
            keywords: List of wake words (e.g., ["jarvis", "computer"])
            sample_rate: Audio sample rate (default: 16000)
            block_size: Audio block size (default: 8000)
            post_wake_buffer_seconds: Seconds of audio to capture after wake word
        """
        if not _SOUNDDEVICE_AVAILABLE:
            raise ImportError("sounddevice required: pip install sounddevice numpy")

        if not _VOSK_AVAILABLE:
            raise ImportError("vosk required: pip install vosk")

        self.model_path = Path(model_path)
        self.keywords = keywords or ["jarvis"]
        self.sample_rate = sample_rate
        self.block_size = block_size
        self.post_wake_buffer_seconds = post_wake_buffer_seconds

        # Initialize Vosk model
        if not self.model_path.exists():
            raise FileNotFoundError(f"Vosk model not found: {self.model_path}")

        logger.info("Loading Vosk model: %s", self.model_path)
        self.model = VoskModel(str(self.model_path))
        self.rec = KaldiRecognizer(self.model, self.sample_rate)
        self.rec.SetWords(True)

        # State
        self._running = False
        self._thread = None
        self._callback: Callable[[str], None] | None = None  # Receives text after wake word
        # Bounded queue to prevent memory leak (~100 blocks = ~6 seconds of audio buffer)
        self._audio_queue = queue.Queue(maxsize=100)
        self._dropped_frames = 0  # Track dropped frames for monitoring

        logger.info(
            "WakeWordDetectorSD initialized: keywords=%s, rate=%d, post-wake-buffer=%.1fs",
            self.keywords,
            self.sample_rate,
            post_wake_buffer_seconds,
        )

    def _audio_callback(self, indata, frames, time_info, status):
        """Audio input callback (called by sounddevice)."""
        if status:
            logger.warning("Audio callback status: %s", status)

        # Validate input data
        if indata is None or len(indata) == 0:
            return

        # Put audio data in queue (non-blocking to prevent audio glitches)
        try:
            self._audio_queue.put_nowait(bytes(indata))
        except queue.Full:
            self._dropped_frames += 1
            # Log periodically (every 100 drops)
            if self._dropped_frames % 100 == 0:
                logger.warning(
                    "Audio queue full, dropped %d frames (processing too slow)",
                    self._dropped_frames
                )

    def start_listening(self, callback: Callable[[], None]):
        """Start listening for wake word (blocking).

        Args:
            callback: Function to call when wake word is detected
        """
        self._callback = callback
        self._running = True

        logger.info("=" * 60)
        logger.info("Wake word detection started")
        logger.info("=" * 60)
        logger.info("Say '%s' to activate", "' or '".join(self.keywords))
        logger.info("Press Ctrl+C to stop")
        logger.info("=" * 60)

        try:
            # Open audio stream
            with sd.RawInputStream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                dtype='int16',
                channels=1,
                callback=self._audio_callback,
            ):
                while self._running:
                    try:
                        # Get audio data from queue
                        data = self._audio_queue.get(timeout=1.0)

                        # Process with Vosk
                        if self.rec.AcceptWaveform(data):
                            # Final result
                            result = json.loads(self.rec.Result())
                            text = result.get("text", "").lower()

                            if text:
                                logger.debug("Recognized: %s", text)

                                # Check for wake word
                                for keyword in self.keywords:
                                    if keyword.lower() in text:
                                        logger.info("Wake word detected: %s (from: %s)", keyword, text)

                                        # Extract command after wake word
                                        # e.g., "jarvis abre youtube" -> "abre youtube"
                                        keyword_pos = text.lower().find(keyword.lower())
                                        command_text = text[keyword_pos + len(keyword):].strip()

                                        logger.info("Extracted command from same phrase: '%s'", command_text)

                                        # Clear audio queue
                                        while not self._audio_queue.empty():
                                            try:
                                                self._audio_queue.get_nowait()
                                            except queue.Empty:
                                                break

                                        # Reset recognizer
                                        self.rec.Reset()

                                        if self._callback:
                                            self._callback(command_text)  # Pass extracted command
                                        break

                        else:
                            # Partial result (just log for debugging, don't trigger on partials)
                            partial = json.loads(self.rec.PartialResult())
                            text = partial.get("partial", "")
                            if text:
                                logger.debug("Partial: %s", text)

                    except queue.Empty:
                        continue
                    except KeyboardInterrupt:
                        logger.info("Interrupted by user")
                        break
                    except Exception as e:
                        logger.exception("Error in audio processing: %s", e)
        finally:
            # Always cleanup Vosk model resources when stopping
            self.cleanup()
            logger.info("Wake word detection stopped")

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
        # Cleanup Vosk resources
        self.cleanup()
        logger.info("Wake word detection stopped")

    def cleanup(self):
        """Release Vosk model resources."""
        if self.rec:
            self.rec = None
        if self.model:
            self.model = None
        logger.debug("Vosk resources released")

    def __del__(self):
        """Cleanup on destruction."""
        try:
            self.cleanup()
        except Exception:
            pass

    @staticmethod
    def is_available() -> bool:
        """Check if this detector can be used."""
        return _SOUNDDEVICE_AVAILABLE and _VOSK_AVAILABLE
