"""TTS Strategy pattern — Phase 4.

TTSRouter picks the best backend by language:
  - Kokoro (EN)  — 82M params, 96× realtime, Apache 2.0
  - Piper  (ES)  — ONNX, offline, fast Spanish voices
  - gTTS         — fallback, requires internet

Usage::

    router = TTSRouter()
    router.speak("Hello world", language="en")   # → Kokoro
    router.speak("Hola mundo",  language="es")   # → Piper → gTTS fallback
"""
from __future__ import annotations

import logging
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Abstract base
# ---------------------------------------------------------------------------

class TTSBackend(ABC):
    """Abstract TTS backend."""

    name: str = "base"

    @abstractmethod
    def speak(self, text: str, language: str = "en") -> bool:
        """Synthesize `text` and play it.  Returns True on success."""
        ...

    @abstractmethod
    def synthesize_to_file(self, text: str, output_path: str | Path, language: str = "en") -> bool:
        """Write synthesized audio to `output_path`. Returns True on success."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if this backend can be used right now."""
        ...


# ---------------------------------------------------------------------------
# Kokoro backend (EN, high quality)
# ---------------------------------------------------------------------------

class KokoroBackend(TTSBackend):
    """Kokoro-82M TTS — Apache 2.0, 96× realtime.

    Install: pip install kokoro>=0.9.0
    Models:  auto-downloaded from HuggingFace on first use.
    """

    name = "kokoro"

    def __init__(self, voice: str = "af_heart", lang_code: str = "a"):
        self._voice = voice
        self._lang_code = lang_code
        self._pipeline = None

    def _get_pipeline(self):
        if self._pipeline is None:
            try:
                from kokoro import KPipeline
                self._pipeline = KPipeline(lang_code=self._lang_code)
            except Exception as exc:
                raise ImportError(f"kokoro not available: {exc}") from exc
        return self._pipeline

    def is_available(self) -> bool:
        try:
            import kokoro  # noqa: F401
            return True
        except ImportError:
            return False

    def synthesize_to_file(self, text: str, output_path: str | Path, language: str = "en") -> bool:
        try:
            import soundfile as sf
            pipeline = self._get_pipeline()
            audio_chunks = []
            for _, _, audio in pipeline(text, voice=self._voice):
                if audio is not None:
                    audio_chunks.append(audio)
            if not audio_chunks:
                return False
            import numpy as np
            combined = np.concatenate(audio_chunks)
            sf.write(str(output_path), combined, 24000)
            return True
        except Exception as exc:
            logger.warning("Kokoro synthesis failed: %s", exc)
            return False

    def speak(self, text: str, language: str = "en") -> bool:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                tmp = f.name
            if self.synthesize_to_file(text, tmp, language):
                _play_audio(tmp)
                return True
            return False
        except Exception as exc:
            logger.warning("Kokoro speak failed: %s", exc)
            return False
        finally:
            # Clean up temp file
            if tmp:
                try:
                    Path(tmp).unlink(missing_ok=True)
                except Exception as e:
                    logger.debug("Failed to remove temp file %s: %s", tmp, e)


# ---------------------------------------------------------------------------
# Piper backend (ES/multilingual, offline)
# ---------------------------------------------------------------------------

class PiperBackend(TTSBackend):
    """Piper TTS — offline ONNX models, fast ES voices.

    Install: pip install piper-tts
    Model:   downloaded via `python -m piper.download --model es_MX-claude-high`
    """

    name = "piper"

    def __init__(self, model_path: str | Path | None = None, config_path: str | Path | None = None):
        self._model_path = str(model_path) if model_path else None
        self._config_path = str(config_path) if config_path else None
        self._voice = None

    def _get_voice(self):
        if self._voice is None:
            try:
                from piper.voice import PiperVoice
                if self._model_path:
                    self._voice = PiperVoice.load(self._model_path, config_path=self._config_path)
                else:
                    raise ValueError("model_path required for PiperBackend")
            except Exception as exc:
                raise ImportError(f"piper not available: {exc}") from exc
        return self._voice

    def is_available(self) -> bool:
        try:
            import piper  # noqa: F401
            return self._model_path is not None and Path(self._model_path).exists()
        except ImportError:
            return False

    def synthesize_to_file(self, text: str, output_path: str | Path, language: str = "es") -> bool:
        try:
            import wave
            voice = self._get_voice()
            with wave.open(str(output_path), "w") as wf:
                voice.synthesize(text, wf)
            return True
        except Exception as exc:
            logger.warning("Piper synthesis failed: %s", exc)
            return False

    def speak(self, text: str, language: str = "es") -> bool:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                tmp = f.name
            if self.synthesize_to_file(text, tmp, language):
                _play_audio(tmp)
                return True
            return False
        except Exception as exc:
            logger.warning("Piper speak failed: %s", exc)
            return False
        finally:
            # Clean up temp file
            if tmp:
                try:
                    Path(tmp).unlink(missing_ok=True)
                except Exception as e:
                    logger.debug("Failed to remove temp file %s: %s", tmp, e)


# ---------------------------------------------------------------------------
# gTTS fallback (online)
# ---------------------------------------------------------------------------

class GTTSBackend(TTSBackend):
    """Google Text-to-Speech — online fallback."""

    name = "gtts"

    def is_available(self) -> bool:
        try:
            import gtts  # noqa: F401
            return True
        except ImportError:
            return False

    def synthesize_to_file(self, text: str, output_path: str | Path, language: str = "es") -> bool:
        try:
            from gtts import gTTS
            tts = gTTS(text=text, lang=language[:2], slow=False)
            tts.save(str(output_path))
            return True
        except Exception as exc:
            logger.warning("gTTS synthesis failed: %s", exc)
            return False

    def speak(self, text: str, language: str = "es") -> bool:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                tmp = f.name
            if self.synthesize_to_file(text, tmp, language):
                _play_audio(tmp)
                return True
            return False
        except Exception as exc:
            logger.warning("gTTS speak failed: %s", exc)
            return False
        finally:
            # Clean up temp file
            if tmp:
                try:
                    Path(tmp).unlink(missing_ok=True)
                except Exception as e:
                    logger.debug("Failed to remove temp file %s: %s", tmp, e)


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

class TTSRouter:
    """Language-aware TTS router.

    Selects backend by language:
        "en" → Kokoro → gTTS
        "es" → Piper  → gTTS
        else → first available backend → gTTS

    Args:
        kokoro: KokoroBackend instance (or None to skip).
        piper:  PiperBackend instance (or None to skip).
        gtts:   GTTSBackend instance (or None to skip).
    """

    def __init__(
        self,
        kokoro: KokoroBackend | None = None,
        piper: PiperBackend | None = None,
        gtts: GTTSBackend | None = None,
    ):
        self._kokoro = kokoro or KokoroBackend()
        self._piper = piper or PiperBackend()
        self._gtts = gtts or GTTSBackend()

    def _priority_for_language(self, language: str) -> list[TTSBackend]:
        lang = language[:2].lower()
        if lang == "en":
            return [self._kokoro, self._gtts]
        if lang == "es":
            return [self._piper, self._gtts]
        return [self._kokoro, self._piper, self._gtts]

    def speak(self, text: str, language: str = "es") -> bool:
        """Speak `text` using the best available backend for `language`."""
        for backend in self._priority_for_language(language):
            if backend.is_available():
                if backend.speak(text, language):
                    return True
                logger.warning("Backend %r failed, trying next", backend.name)
        logger.error("All TTS backends failed for language=%r", language)
        return False

    def synthesize_to_file(self, text: str, output_path: str | Path, language: str = "es") -> bool:
        """Synthesize `text` to file using best available backend."""
        for backend in self._priority_for_language(language):
            if backend.is_available():
                if backend.synthesize_to_file(text, output_path, language):
                    return True
        return False

    def available_backends(self) -> list[str]:
        return [b.name for b in [self._kokoro, self._piper, self._gtts] if b.is_available()]


# ---------------------------------------------------------------------------
# Audio playback helper
# ---------------------------------------------------------------------------

def _play_audio(path: str) -> None:
    """Best-effort audio playback — platform-dependent."""
    import subprocess
    import sys
    from pathlib import Path

    try:
        if sys.platform == "darwin":
            subprocess.run(["afplay", path], check=False)
        elif sys.platform == "win32":
            import time

            if path.endswith('.wav'):
                # WAV: use winsound (built-in, silent)
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME)
            else:
                # MP3: use PowerShell MediaPlayer (silent, no window)
                file_size = Path(path).stat().st_size if Path(path).exists() else 0
                estimated_duration = max(2.0, file_size / 10000)

                # Convert to Windows path format
                win_path = str(Path(path).resolve()).replace('/', '\\')

                # Use PowerShell MediaPlayer - completely silent
                ps_cmd = f'''powershell -WindowStyle Hidden -Command "Add-Type -AssemblyName presentationCore; $player = New-Object System.Windows.Media.MediaPlayer; $player.Open('{win_path}'); $player.Play(); Start-Sleep -Seconds {int(estimated_duration) + 1}"'''
                subprocess.run(ps_cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        else:
            # Linux: try multiple players
            for player in ("aplay", "paplay", "mpg123", "ffplay"):
                try:
                    subprocess.run([player, "-q", path], check=True, timeout=30)
                    return
                except (FileNotFoundError, subprocess.CalledProcessError):
                    continue
            logger.warning("No audio player found. Install aplay or mpg123.")
    except Exception as e:
        logger.warning("Audio playback failed: %s", e)
