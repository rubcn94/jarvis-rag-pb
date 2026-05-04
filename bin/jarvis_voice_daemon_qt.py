"""JARVIS Voice Daemon with Qt Integration - Non-blocking version.

This version properly integrates PyQt6 event loop with wake word detection,
avoiding the "not responding" widget issue.

Usage::

    python jarvis_voice_daemon_qt.py --model-path models/vosk-model-small-es-0.42
"""
import argparse
import logging
import os
import sys
import tempfile
import time
from pathlib import Path

# Add project root to path (bin/ parent directory)
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator
from jarvis.voice.stt import FasterWhisperSTT
from jarvis.voice.status_widget_qt import StatusWidgetQt, DaemonStatus

# Wake word (sounddevice version for non-blocking)
from jarvis.voice.wake_word_sounddevice import WakeWordDetectorSD

# TTS is optional
try:
    from jarvis.voice.tts import TTSRouter
    _TTS_AVAILABLE = True
except ImportError:
    TTSRouter = None
    _TTS_AVAILABLE = False

# Qt imports
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import QTimer, QThread, pyqtSignal
    _PYQT_AVAILABLE = True
except ImportError:
    _PYQT_AVAILABLE = False

# Configure logging to file AND console
log_dir = Path(__file__).parent.parent / 'logs'
log_dir.mkdir(exist_ok=True)
log_file = log_dir / 'jarvis_daemon_voice.log'

# Create handlers
file_handler = logging.FileHandler(log_file, encoding='utf-8')
console_handler = logging.StreamHandler(sys.stdout)

# Set format
log_format = logging.Formatter(
    '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
file_handler.setFormatter(log_format)
console_handler.setFormatter(log_format)

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    handlers=[file_handler, console_handler]
)

# Silence verbose third-party loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("transformers").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)
logger.info(f"Logging to file: {log_file}")


class WakeWordThread(QThread):
    """Thread for wake word detection (non-blocking)."""

    wake_word_detected = pyqtSignal(str)  # Emits command text

    def __init__(self, model_path: str, keywords: list[str]):
        super().__init__()
        self.model_path = model_path
        self.keywords = keywords
        self._running = False
        self.detector = None

    def run(self):
        """Run wake word detection in background thread."""
        self._running = True

        # Initialize detector in this thread
        self.detector = WakeWordDetectorSD(
            model_path=self.model_path,
            keywords=self.keywords,
        )

        logger.info("Wake word thread started")

        # Callback to emit signal
        def on_wake(command: str):
            self.wake_word_detected.emit(command)

        # Start listening (blocking in this thread)
        try:
            self.detector.start_listening(callback=on_wake)
        except Exception as e:
            logger.exception("Error in wake word thread: %s", e)

        logger.info("Wake word thread stopped")

    def stop(self):
        """Stop wake word detection."""
        self._running = False
        if self.detector:
            self.detector.stop_background()


class JarvisVoiceDaemonQt(QApplication):
    """JARVIS Voice Daemon with Qt integration."""

    def __init__(
        self,
        wake_word: str = "jarvis",
        model_path: str | None = None,
        stt_model: str = "base",
        tts_enabled: bool = True,
    ):
        """Initialize daemon with Qt integration.

        Args:
            wake_word: Wake word keyword
            model_path: Vosk model path
            stt_model: Whisper model size
            tts_enabled: Enable TTS
        """
        # Initialize QApplication
        super().__init__(sys.argv)

        self.wake_word = wake_word
        self.tts_enabled = tts_enabled
        self._stop_file = Path(".jarvis_stop")

        # Initialize widget
        logger.info("Initializing status widget...")
        self.widget = StatusWidgetQt()
        self.widget.start()
        self.widget.set_status(DaemonStatus.IDLE)

        # Initialize JARVIS orchestrator
        logger.info("Initializing JARVIS orchestrator...")
        config = JarvisConfig()
        self.jarvis = JarvisOrchestrator(config)

        # Initialize STT
        logger.info("Initializing STT (faster-whisper %s)...", stt_model)
        self.stt = FasterWhisperSTT(
            model_size=stt_model,
            device="cpu",
            compute_type="int8",
            language="es",
        )

        # Initialize TTS
        self.tts = None
        if tts_enabled and _TTS_AVAILABLE:
            try:
                logger.info("Initializing TTS...")
                self.tts = TTSRouter()
            except Exception as e:
                logger.warning("TTS not available: %s", e)

        # Initialize wake word thread
        logger.info("Initializing wake word detector thread...")
        if not model_path:
            raise ValueError("model_path required")

        self.wake_thread = WakeWordThread(
            model_path=model_path,
            keywords=[wake_word],
        )
        self.wake_thread.wake_word_detected.connect(self._on_wake_word)

        # Timer to check stop file
        self.stop_timer = QTimer()
        self.stop_timer.timeout.connect(self._check_stop_file)
        self.stop_timer.start(1000)  # Check every second

        logger.info("JARVIS Voice Daemon initialized (Qt integrated)")
        logger.info("  Wake word: '%s'", wake_word)
        logger.info("  Model: %s", model_path)
        logger.info("  STT: %s", stt_model)
        logger.info("  TTS: %s", "enabled" if self.tts else "disabled")

    def start_daemon(self):
        """Start daemon (non-blocking, uses Qt event loop)."""
        # Remove stop file
        if self._stop_file.exists():
            self._stop_file.unlink()

        logger.info("=" * 60)
        logger.info("JARVIS Voice Daemon Started (Qt Integration)")
        logger.info("=" * 60)
        logger.info("Say '%s' to activate", self.wake_word)
        logger.info("Create file '.jarvis_stop' or Ctrl+C to stop")
        logger.info("=" * 60)

        # Set to listening
        self.widget.set_status(DaemonStatus.LISTENING)

        # TTS greeting
        if self.tts:
            QTimer.singleShot(1000, lambda: self.tts.speak("JARVIS activado y listo"))

        # Start wake word thread
        self.wake_thread.start()

        # Run Qt event loop
        return self.exec()

    def _on_wake_word(self, command_from_wake: str):
        """Handle wake word detection (runs in main Qt thread)."""
        try:
            logger.info("Wake word detected! Command: '%s'", command_from_wake)

            # Show widget
            self.widget.show()
            self.widget.set_status(DaemonStatus.WAKE_DETECTED)

            # If command in wake phrase, use it
            if command_from_wake.strip():
                command = command_from_wake
                logger.info("Using command from wake phrase")
            else:
                # Record new command
                if self.tts:
                    self.tts.speak("Sí?")

                # Change to PROCESSING (orange) while listening to command
                self.widget.set_status(DaemonStatus.PROCESSING)

                logger.info("Recording command...")
                time.sleep(0.5)

                audio_file = self._record_audio(duration=4)

                # Check if recording succeeded
                if not audio_file:
                    logger.error("Failed to record audio from microphone")
                    if self.tts:
                        self.tts.speak("Error de micrófono, no puedo escucharte")
                    self.widget.set_status(DaemonStatus.ERROR)
                    return  # Return to listening mode without crashing

                logger.info("Transcribing...")
                result = self.stt.transcribe(audio_file)
                command = result.text

                if audio_file.exists():
                    audio_file.unlink()

            logger.info("Command: %s", command)

            # Execute
            if command.strip():
                self.widget.set_status(DaemonStatus.PROCESSING)

                # Let orchestrator handle command splitting and context
                # (handles contextual search like "abre youtube y busca aitana")
                logger.info("Executing command: %s", command)

                try:
                    response = self.jarvis.process_query(command)
                    success = response.get("success", False)

                    if success:
                        logger.info("Command executed successfully")

                        # Announce action with TTS (what is being opened)
                        if self.tts:
                            announcement = self._generate_tts_announcement(command, response)
                            if announcement:
                                logger.info(f"TTS announcement: {announcement}")
                                self.tts.speak(announcement)
                    else:
                        # Command failed - determine reason
                        error_msg = response.get("answer", "")
                        logger.error("Command failed: %s", error_msg)

                        # Check if it's an invalid query
                        tool_result = response.get("tool_result", {})
                        is_invalid_query = tool_result.get("data", {}).get("invalid_query", False)

                        if is_invalid_query:
                            logger.warning("Invalid/gibberish query detected")
                            self.widget.set_status(DaemonStatus.ERROR)
                            if self.tts:
                                self.tts.speak("No he entendido lo que quieres abrir. Intenta de nuevo")
                        else:
                            # Generic error
                            self.widget.set_status(DaemonStatus.ERROR)
                            if self.tts:
                                self.tts.speak("Lo siento, hubo un error")

                except Exception as e:
                    logger.exception("Error executing command: %s", e)
                    self.widget.set_status(DaemonStatus.ERROR)
                    if self.tts:
                        self.tts.speak("Error ejecutando comando")
            else:
                logger.warning("Empty command")
                if self.tts:
                    self.tts.speak("No te he entendido")

            # Return to listening
            self.widget.set_status(DaemonStatus.LISTENING)
            logger.info("Returning to listening mode")

        except Exception as e:
            logger.exception("Error in wake word handler: %s", e)
            self.widget.set_status(DaemonStatus.ERROR)

    def _generate_tts_announcement(self, command: str, response: dict) -> str:
        """Generate natural TTS announcement based on command and response.

        Args:
            command: User's original command
            response: Response dict from orchestrator

        Returns:
            Announcement string to speak, or empty string if none needed
        """
        import re

        # Check if it's a compound command that was optimized
        metadata = response.get("metadata", {})
        is_contextual_search = metadata.get("optimized_as_contextual_search", False)

        # Extract tool result data
        tool_result = response.get("tool_result", {})
        tool_data = tool_result.get("data", {})

        # Pattern 1: Contextual search (e.g., "abre youtube y busca aitana")
        if is_contextual_search:
            # Extract search query from tool data
            search_query = tool_data.get("search_query", "")
            if search_query:
                # Extract service name from command
                service_match = re.search(r'\b(youtube|spotify|netflix|github|google)\b', command.lower())
                if service_match:
                    service = service_match.group(1)
                    return f"Buscando {search_query} en {service.capitalize()}"

        # Pattern 2: Simple open command
        answer = response.get("answer", "")
        if "Abierto en navegador" in answer or "App abierta" in answer:
            # Try to extract what was opened
            # Examples:
            # - "🌐 Abierto en navegador: https://www.youtube.com"
            # - "✅ App abierta: YouTube"

            # Check for app name patterns
            if "youtube" in command.lower():
                return "Abriendo YouTube"
            elif "netflix" in command.lower():
                return "Abriendo Netflix"
            elif "spotify" in command.lower():
                return "Abriendo Spotify"
            elif "gmail" in command.lower():
                return "Abriendo Gmail"
            elif "github" in command.lower():
                return "Abriendo GitHub"
            elif "google" in command.lower():
                return "Abriendo Google"
            elif "whatsapp" in command.lower():
                return "Abriendo WhatsApp"
            elif "telegram" in command.lower():
                return "Abriendo Telegram"
            elif "instagram" in command.lower():
                return "Abriendo Instagram"
            elif "twitter" in command.lower() or " x " in command.lower():
                return "Abriendo Twitter"
            else:
                # Generic
                return "Abriendo"

        # Pattern 3: Search command
        if "Buscando en Google" in answer:
            search_match = re.search(r"'([^']+)'", answer)
            if search_match:
                search_term = search_match.group(1)
                return f"Buscando {search_term}"

        # Pattern 4: Compound command with multiple actions
        if "Ejecuté" in answer and "acciones" in answer:
            return "Listo"

        # Default: no announcement
        return ""

    def _record_audio(self, duration: int = 4) -> Path | None:
        """Record audio from microphone.

        Returns:
            Path to recorded audio file, or None if recording failed
        """
        import sounddevice as sd
        import wave

        RATE = 16000
        CHANNELS = 1

        logger.info("Recording %ds...", duration)

        try:
            recording = sd.rec(
                int(duration * RATE),
                samplerate=RATE,
                channels=CHANNELS,
                dtype='int16'
            )
            sd.wait()

            temp_file = Path(tempfile.gettempdir()) / f"jarvis_cmd_{int(time.time())}.wav"

            with wave.open(str(temp_file), 'wb') as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(2)
                wf.setframerate(RATE)
                wf.writeframes(recording.tobytes())

            return temp_file

        except Exception as e:
            logger.error("Microphone recording failed: %s", e)
            return None

    def _check_stop_file(self):
        """Check for stop file."""
        if self._stop_file.exists():
            logger.info("Stop file detected")
            self.stop_daemon()

    def stop_daemon(self):
        """Stop daemon gracefully."""
        logger.info("Stopping daemon...")

        self.stop_timer.stop()
        self.wake_thread.stop()
        self.wake_thread.wait(2000)  # Wait 2s for thread

        if self.widget:
            self.widget.stop()

        self.quit()
        logger.info("Daemon stopped")


def main():
    """Main entry point."""
    if not _PYQT_AVAILABLE:
        logger.error("PyQt6 required: pip install PyQt6")
        return 1

    parser = argparse.ArgumentParser(
        description="JARVIS Voice Daemon with Qt Integration"
    )

    parser.add_argument(
        "--model-path",
        default="models/vosk-model-small-es-0.42",
        help="Vosk model path",
    )

    parser.add_argument(
        "--wake-word",
        default="jarvis",
        help="Wake word",
    )

    parser.add_argument(
        "--stt-model",
        default="base",
        help="Whisper STT model",
    )

    parser.add_argument(
        "--no-tts",
        action="store_true",
        help="Disable TTS",
    )

    args = parser.parse_args()

    try:
        daemon = JarvisVoiceDaemonQt(
            wake_word=args.wake_word,
            model_path=args.model_path,
            stt_model=args.stt_model,
            tts_enabled=not args.no_tts,
        )

        return daemon.start_daemon()

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        return 0
    except Exception as e:
        logger.exception("Fatal error")
        return 1


if __name__ == "__main__":
    sys.exit(main())
