"""JARVIS Voice Daemon with LOUD BEEP to indicate when to speak command.

Modification: Adds audible beep after wake word detection so user knows
when to start speaking the command.
"""
import winsound
from jarvis_voice_daemon import JarvisVoiceDaemon, main, interactive_setup
import argparse
import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


class JarvisVoiceDaemonWithBeep(JarvisVoiceDaemon):
    """Enhanced daemon with audible beep feedback."""

    def _on_wake_word(self):
        """Callback when wake word is detected - with LOUD BEEP."""
        logger.info("Wake word detected! Listening for command...")

        # BEEP (1000 Hz, 300ms) - Windows system beep
        try:
            winsound.Beep(1000, 300)  # 1kHz tone for 300ms
        except Exception as e:
            logger.warning("Could not play beep: %s", e)

        # Continue with normal flow
        super()._on_wake_word()


if __name__ == "__main__":
    # Use same argument parsing as original
    parser = argparse.ArgumentParser(
        description="JARVIS Voice Daemon with Beep - Background voice control service",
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
        }

    # Validate
    if config["wake_engine"] == "porcupine" and not config["access_key"]:
        logger.error("Porcupine engine requires --access-key or PORCUPINE_ACCESS_KEY env var")
        logger.error("Get free key at: https://console.picovoice.ai/")
        logger.error("Or run with --interactive for setup wizard")
        sys.exit(1)

    if config["wake_engine"] == "vosk" and not config["model_path"]:
        logger.error("Vosk engine requires --model-path")
        logger.error("Download models from: https://alphacephei.com/vosk/models")
        sys.exit(1)

    # Create and start daemon WITH BEEP
    try:
        daemon = JarvisVoiceDaemonWithBeep(**config)
        daemon.start()
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.exception("Fatal error")
        sys.exit(1)

    sys.exit(0)
