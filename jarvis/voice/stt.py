"""Speech-to-Text — faster-whisper backend (Phase 4).

faster-whisper is a CTranslate2-based reimplementation of OpenAI Whisper
that runs ~4× faster at equivalent accuracy.

Supported models: tiny, base, small, medium, large-v2, large-v3,
                  large-v3-turbo (recommended for production).

Usage::

    stt = FasterWhisperSTT(model_size="large-v3-turbo", device="cpu")
    result = stt.transcribe("audio.wav")
    print(result.text, result.language, result.segments)
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

try:
    from faster_whisper import WhisperModel as _WhisperModel
    _AVAILABLE = True
except ImportError:
    _WhisperModel = None  # type: ignore[assignment,misc]
    _AVAILABLE = False


@dataclass
class TranscriptSegment:
    """A single timestamped segment from the transcription."""
    start: float
    end: float
    text: str
    words: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class STTResult:
    """Result of a transcription call."""
    text: str
    language: str
    language_probability: float
    segments: list[TranscriptSegment] = field(default_factory=list)
    duration_s: float = 0.0
    latency_ms: float = 0.0


class FasterWhisperSTT:
    """faster-whisper drop-in STT backend.

    Args:
        model_size:    Whisper model variant (default: ``"base"``).
                       Use ``"large-v3-turbo"`` for production quality.
        device:        ``"cpu"`` | ``"cuda"`` | ``"auto"`` (default: cpu).
        compute_type:  Quantization: ``"int8"``, ``"float16"``, ``"float32"``.
        language:      Force language code (``"es"``, ``"en"``…) or None
                       for auto-detect.
        beam_size:     Beam search size (higher = better but slower).
    """

    def __init__(
        self,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        language: str | None = None,
        beam_size: int = 5,
    ):
        if not _AVAILABLE:
            raise ImportError(
                "faster-whisper required: pip install faster-whisper\n"
                "Also needs ffmpeg: apt install ffmpeg"
            )
        self.model_size = model_size
        self.language = language
        self.beam_size = beam_size
        self._model = _WhisperModel(model_size, device=device, compute_type=compute_type)
        logger.info("FasterWhisperSTT loaded: %s on %s (%s)", model_size, device, compute_type)

    def transcribe(self, audio_path: str | Path) -> STTResult:
        """Transcribe an audio file.

        Args:
            audio_path: Path to WAV/MP3/FLAC/OGG file.

        Returns:
            STTResult with text, language, and segment list.
        """
        t0 = time.monotonic()
        segments_iter, info = self._model.transcribe(
            str(audio_path),
            beam_size=self.beam_size,
            language=self.language,
            word_timestamps=False,
        )

        seg_list: list[TranscriptSegment] = []
        full_text_parts: list[str] = []

        for seg in segments_iter:
            seg_list.append(TranscriptSegment(
                start=seg.start,
                end=seg.end,
                text=seg.text.strip(),
            ))
            full_text_parts.append(seg.text.strip())

        return STTResult(
            text=" ".join(full_text_parts).strip(),
            language=info.language,
            language_probability=info.language_probability,
            segments=seg_list,
            duration_s=info.duration,
            latency_ms=(time.monotonic() - t0) * 1000,
        )

    @staticmethod
    def is_available() -> bool:
        return _AVAILABLE
