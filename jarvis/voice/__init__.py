"""JARVIS voice layer — Phase 4.

STT: FasterWhisperSTT (drop-in, 4× faster than original Whisper)
TTS: TTSRouter — Kokoro (EN) → Piper (ES) → gTTS fallback
"""
from jarvis.voice.stt import FasterWhisperSTT, STTResult
from jarvis.voice.tts import GTTSBackend, KokoroBackend, PiperBackend, TTSRouter

__all__ = [
    "FasterWhisperSTT",
    "STTResult",
    "TTSRouter",
    "KokoroBackend",
    "PiperBackend",
    "GTTSBackend",
]
