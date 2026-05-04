"""JARVIS Voice Daemon - Background voice control service.

Runs in background listening for wake word ("Jarvis"), then:
1. Wakes up on keyword detection
2. Records audio command
3. Transcribes with faster-whisper
4. Executes command via JARVIS orchestrator
5. Speaks response via TTS
6. Returns to sleep mode

Usage::

    # Interactive setup (recommended)
    python jarvis_voice_daemon.py

    # With Porcupine (recommended - requires free access key)
    python jarvis_voice_daemon.py --engine porcupine --access-key YOUR_KEY

    # With Vosk (100% offline, no registration)
    python jarvis_voice_daemon.py --engine vosk --model-path models/vosk-model-small-es-0.42

    # Run in background (Windows)
    start /B python jarvis_voice_daemon.py

    # Stop daemon
    Ctrl+C or create file: .jarvis_stop

Environment variables:
    PORCUPINE_ACCESS_KEY - Porcupine access key (get free at console.picovoice.ai)
    JARVIS_WAKE_WORD - Custom wake word (default: "jarvis")
    JARVIS_VOICE_ENGINE - Wake engine: "porcupine" | "vosk" (default: "porcupine")
"""
import argparse
import logging
import os
import signal
import sys
import tempfile
import time
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator
from jarvis.voice.wake_word_sounddevice import WakeWordDetectorSD
from jarvis.voice.stt import FasterWhisperSTT
from jarvis.voice.status_widget_qt import StatusWidgetQt, DaemonStatus

# TTS is optional
try:
    from jarvis.voice.tts import TTSRouter
    _TTS_AVAILABLE = True
except ImportError:
    TTSRouter = None
    _TTS_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logger = logging.getLogger(__name__)


class JarvisVoiceDaemon:
    """Background voice control daemon."""

    def __init__(
        self,
        wake_engine: str = "porcupine",
        access_key: str | None = None,
        wake_word: str = "jarvis",
        model_path: str | None = None,
        stt_model: str = "base",
        tts_enabled: bool = True,
        widget_enabled: bool = True,
    ):
        """Initialize voice daemon.

        Args:
            wake_engine: "porcupine" or "vosk"
            access_key: Porcupine access key (required if engine=porcupine)
            wake_word: Wake word keyword (default: "jarvis")
            model_path: Vosk model path (required if engine=vosk)
            stt_model: Whisper model size (tiny/base/small/medium/large-v3-turbo)
            tts_enabled: Enable text-to-speech responses
            widget_enabled: Show status widget
        """
        self.wake_word = wake_word
        self.tts_enabled = tts_enabled
        self._running = False
        self._stop_file = Path(".jarvis_stop")

        # Initialize status widget
        self.widget = None
        if widget_enabled:
            try:
                self.widget = StatusWidgetQt()
                self.widget.start()
                time.sleep(0.5)  # Let widget initialize
            except Exception as e:
                logger.warning("Could not start status widget: %s", e)

        # Initialize JARVIS orchestrator
        logger.info("Initializing JARVIS orchestrator...")
        config = JarvisConfig()
        self.jarvis = JarvisOrchestrator(config)

        # Initialize wake word detector (using sounddevice version)
        logger.info("Initializing wake word detector (vosk+sounddevice)...")
        if not model_path:
            raise ValueError("model_path required for Vosk wake word detection")

        self.wake_detector = WakeWordDetectorSD(
            model_path=model_path,
            keywords=[wake_word],
        )

        # Initialize STT (faster-whisper)
        logger.info("Initializing STT (faster-whisper %s)...", stt_model)
        self.stt = FasterWhisperSTT(
            model_size=stt_model,
            device="cpu",
            compute_type="int8",
            language="es",  # Force Spanish (use "en" for English)
        )

        # Initialize TTS (optional)
        self.tts = None
        if tts_enabled and _TTS_AVAILABLE:
            try:
                logger.info("Initializing TTS...")
                self.tts = TTSRouter()
            except Exception as e:
                logger.warning("TTS not available: %s", e)
        elif tts_enabled and not _TTS_AVAILABLE:
            logger.warning("TTS requested but not available (missing dependencies)")

        logger.info("JARVIS Voice Daemon initialized")
        logger.info("  Wake word: '%s'", wake_word)
        logger.info("  Wake engine: vosk+sounddevice")
        logger.info("  Model path: %s", model_path)
        logger.info("  STT model: %s", stt_model)
        logger.info("  TTS: %s", "enabled" if self.tts else "disabled")

    def _on_wake_word(self, command_from_wake: str = ""):
        """Callback when wake word is detected.

        Args:
            command_from_wake: Command extracted from same phrase as wake word
                              (e.g., "jarvis abre youtube" -> "abre youtube")
        """
        try:
            # Re-show widget if it was hidden
            if self.widget:
                self.widget.show()

            if self.widget:
                self.widget.set_status(DaemonStatus.WAKE_DETECTED)

            logger.info("Wake word detected! Command from wake phrase: '%s'", command_from_wake)
        except Exception as e:
            logger.exception("Error in widget update: %s", e)

        # If command was already in the wake phrase, use it directly
        if command_from_wake.strip():
            command = command_from_wake
            logger.info("Using command from wake phrase: %s", command)
        else:
            # No command in wake phrase, record new audio
            if self.tts:
                self.tts.speak("Sí?")

            logger.info("No command in wake phrase, recording...")
            time.sleep(0.5)

            # Record audio command (4 seconds)
            audio_file = self._record_audio(duration=4)

            # Transcribe
            logger.info("Transcribing command...")
            result = self.stt.transcribe(audio_file)
            command = result.text

            # Cleanup
            if audio_file.exists():
                audio_file.unlink()

        logger.info("Final command: %s", command)

        # Execute command if not empty
        if command.strip():
            # Split multiple commands separated by " y " (and)
            commands = [cmd.strip() for cmd in command.split(" y ") if cmd.strip()]

            if len(commands) > 1:
                logger.info("Detected %d commands: %s", len(commands), commands)

            for idx, cmd in enumerate(commands, 1):
                if self.widget:
                    self.widget.set_status(DaemonStatus.PROCESSING)

                if len(commands) > 1:
                    logger.info("Executing command %d/%d: %s", idx, len(commands), cmd)
                else:
                    logger.info("Executing command: %s", cmd)

                # Announce action before executing
                if self.tts:
                    # Extract action verb for confirmation
                    cmd_lower = cmd.lower()
                    if "abre" in cmd_lower or "abrir" in cmd_lower:
                        app_name = cmd_lower.replace("abre", "").replace("abrir", "").strip()
                        self.tts.speak(f"Abriendo {app_name}")
                    elif "busca" in cmd_lower or "buscar" in cmd_lower:
                        search_term = cmd_lower.replace("busca en", "").replace("busca", "").replace("buscar", "").replace("google", "").strip()
                        self.tts.speak(f"Buscando {search_term}")
                    elif "cierra" in cmd_lower or "cerrar" in cmd_lower:
                        app_name = cmd_lower.replace("cierra", "").replace("cerrar", "").strip()
                        self.tts.speak(f"Cerrando {app_name}")

                try:
                    response = self.jarvis.process_query(cmd)
                    answer = response.get("answer", "No tengo respuesta")
                    success = response.get("success", False)

                    if success:
                        logger.info("Response: %s", answer)
                        if self.widget:
                            self.widget.set_status(DaemonStatus.SPEAKING)
                        # Don't repeat confirmation if already announced
                        # if self.tts:
                        #     self.tts.speak(answer)
                    else:
                        logger.error("Command failed: %s", answer)
                        if self.widget:
                            self.widget.set_status(DaemonStatus.ERROR)
                        if self.tts:
                            self.tts.speak("Lo siento, hubo un error")
                        else:
                            print(f"\n[ERROR] {answer}\n")

                except Exception as e:
                    logger.exception("Error executing command: %s", cmd)
                    if self.tts:
                        self.tts.speak("Error ejecutando comando")

                # Small delay between commands
                if idx < len(commands):
                    time.sleep(0.5)
        else:
            logger.warning("Empty command, no speech detected")
            if self.widget:
                self.widget.set_status(DaemonStatus.SPEAKING)
            if self.tts:
                self.tts.speak("No te he entendido")

        # Return to listening mode
        try:
            if self.widget:
                self.widget.set_status(DaemonStatus.LISTENING)
        except Exception as e:
            logger.exception("Error updating widget status: %s", e)

        logger.info("Returning to sleep mode...")

    def _record_audio(self, duration: int = 5) -> Path:
        """Record audio from microphone.

        Args:
            duration: Recording duration in seconds

        Returns:
            Path to recorded WAV file
        """
        try:
            import sounddevice as sd
            import numpy as np
        except ImportError:
            raise ImportError(
                "sounddevice required for recording. Install with:\n"
                "pip install sounddevice numpy"
            )

        import wave

        RATE = 16000
        CHANNELS = 1

        logger.info("Recording for %d seconds...", duration)

        # Record audio
        recording = sd.rec(
            int(duration * RATE),
            samplerate=RATE,
            channels=CHANNELS,
            dtype='int16'
        )
        sd.wait()  # Wait until recording is finished

        # Save to temp file
        temp_file = Path(tempfile.gettempdir()) / f"jarvis_command_{int(time.time())}.wav"

        with wave.open(str(temp_file), 'wb') as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)  # int16 = 2 bytes
            wf.setframerate(RATE)
            wf.writeframes(recording.tobytes())

        logger.info("Audio saved to: %s", temp_file)
        return temp_file

    def start(self):
        """Start daemon (blocking)."""
        self._running = True

        # Remove stop file if exists
        if self._stop_file.exists():
            self._stop_file.unlink()

        logger.info("=" * 60)
        logger.info("JARVIS Voice Daemon Started")
        logger.info("=" * 60)
        logger.info("Say '%s' to activate", self.wake_word)
        logger.info("Create file '.jarvis_stop' or press Ctrl+C to stop")
        logger.info("=" * 60)

        # TTS greeting
        if self.tts:
            time.sleep(1)  # Wait for audio system to initialize
            self.tts.speak("JARVIS activado y listo")

        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        # Start wake word detector (blocking)
        try:
            self.wake_detector.start_listening(callback=self._on_wake_word)
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        except Exception as e:
            logger.exception("Fatal error in wake word detector: %s", e)
        finally:
            self.stop()

    def stop(self):
        """Stop daemon."""
        if not self._running:
            return

        logger.info("Stopping JARVIS Voice Daemon...")
        self._running = False
        self.wake_detector.stop_background()

        if self.widget:
            self.widget.stop()

        logger.info("Stopped")

    def _signal_handler(self, signum, frame):
        """Handle termination signals."""
        logger.info("Received signal %d", signum)
        self.stop()
        sys.exit(0)

    def _check_stop_file(self):
        """Check if stop file exists."""
        return self._stop_file.exists()


def interactive_setup() -> dict:
    """Interactive setup wizard.

    Returns:
        Dict with configuration options
    """
    print("\n" + "=" * 60)
    print("JARVIS Voice Daemon - Interactive Setup")
    print("=" * 60 + "\n")

    # Wake engine
    print("Wake Word Engine:")
    print("  1. Porcupine (recommended) - Fast, lightweight, offline")
    print("     Requires free access key from: https://console.picovoice.ai/")
    print("  2. Vosk - 100% offline, no registration")
    print()

    engine_choice = input("Select engine [1/2] (default: 1): ").strip() or "1"
    wake_engine = "porcupine" if engine_choice == "1" else "vosk"

    access_key = None
    model_path = None

    if wake_engine == "porcupine":
        print("\n" + "-" * 60)
        print("Porcupine Setup")
        print("-" * 60)
        print("1. Go to: https://console.picovoice.ai/")
        print("2. Sign up (free)")
        print("3. Create an AccessKey")
        print("4. Paste it below\n")

        access_key = os.getenv("PORCUPINE_ACCESS_KEY")
        if access_key:
            print(f"Found PORCUPINE_ACCESS_KEY in environment: {access_key[:20]}...")
            use_env = input("Use this key? [Y/n]: ").strip().lower()
            if use_env == "n":
                access_key = None

        if not access_key:
            access_key = input("Porcupine AccessKey: ").strip()

    elif wake_engine == "vosk":
        print("\n" + "-" * 60)
        print("Vosk Setup")
        print("-" * 60)
        print("Download a Vosk model from: https://alphacephei.com/vosk/models")
        print("Recommended: vosk-model-small-es-0.42 (Spanish)")
        print("Extract to: models/vosk-model-small-es-0.42/\n")

        default_path = "models/vosk-model-small-es-0.42"
        model_path = input(f"Model path (default: {default_path}): ").strip() or default_path

    # Wake word
    print("\n" + "-" * 60)
    default_wake = "jarvis"
    wake_word = input(f"Wake word (default: {default_wake}): ").strip() or default_wake

    # STT model
    print("\n" + "-" * 60)
    print("Whisper STT Model:")
    print("  tiny   - Fastest, lowest quality")
    print("  base   - Good balance (recommended)")
    print("  small  - Better quality")
    print("  medium - High quality, slower")
    print("  large-v3-turbo - Best quality, slowest")
    print()

    stt_model = input("STT model (default: base): ").strip() or "base"

    # TTS
    print("\n" + "-" * 60)
    tts_choice = input("Enable TTS responses? [Y/n]: ").strip().lower()
    tts_enabled = tts_choice != "n"

    print("\n" + "=" * 60)
    print("Configuration Summary")
    print("=" * 60)
    print(f"  Wake engine: {wake_engine}")
    print(f"  Wake word: {wake_word}")
    print(f"  STT model: {stt_model}")
    print(f"  TTS: {'enabled' if tts_enabled else 'disabled'}")
    print("=" * 60 + "\n")

    confirm = input("Start daemon? [Y/n]: ").strip().lower()
    if confirm == "n":
        print("Aborted")
        sys.exit(0)

    return {
        "wake_engine": wake_engine,
        "access_key": access_key,
        "wake_word": wake_word,
        "model_path": model_path,
        "stt_model": stt_model,
        "tts_enabled": tts_enabled,
    }


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="JARVIS Voice Daemon - Background voice control service",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--engine",
        choices=["porcupine", "vosk"],
        default=os.getenv("JARVIS_VOICE_ENGINE", "porcupine"),
        help="Wake word engine (default: porcupine)",
    )

    parser.add_argument(
        "--access-key",
        default=os.getenv("PORCUPINE_ACCESS_KEY"),
        help="Porcupine access key (or set PORCUPINE_ACCESS_KEY env var)",
    )

    parser.add_argument(
        "--wake-word",
        default=os.getenv("JARVIS_WAKE_WORD", "jarvis"),
        help="Wake word keyword (default: jarvis)",
    )

    parser.add_argument(
        "--model-path",
        help="Vosk model path (required if engine=vosk)",
    )

    parser.add_argument(
        "--stt-model",
        default="base",
        help="Whisper STT model size (default: base)",
    )

    parser.add_argument(
        "--no-tts",
        action="store_true",
        help="Disable TTS responses",
    )

    parser.add_argument(
        "--no-widget",
        action="store_true",
        help="Disable status widget",
    )

    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Run interactive setup wizard",
    )

    args = parser.parse_args()

    # Interactive setup
    if args.interactive or (not args.access_key and args.engine == "porcupine"):
        config = interactive_setup()
    else:
        config = {
            "wake_engine": args.engine,
            "access_key": args.access_key,
            "wake_word": args.wake_word,
            "model_path": args.model_path,
            "stt_model": args.stt_model,
            "tts_enabled": not args.no_tts,
            "widget_enabled": not args.no_widget,
        }

    # Validate
    if config["wake_engine"] == "porcupine" and not config["access_key"]:
        logger.error("Porcupine engine requires --access-key or PORCUPINE_ACCESS_KEY env var")
        logger.error("Get free key at: https://console.picovoice.ai/")
        logger.error("Or run with --interactive for setup wizard")
        return 1

    if config["wake_engine"] == "vosk" and not config["model_path"]:
        logger.error("Vosk engine requires --model-path")
        logger.error("Download models from: https://alphacephei.com/vosk/models")
        return 1

    # Create and start daemon
    try:
        daemon = JarvisVoiceDaemon(**config)
        daemon.start()
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.exception("Fatal error")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
