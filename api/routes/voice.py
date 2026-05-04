"""Voice endpoints: /voice/stt and /voice/tts."""
from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse

from api.schemas import STTResponse, TTSRequest

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/stt", response_model=STTResponse)
async def speech_to_text(file: UploadFile):
    """Transcribe an uploaded audio file using faster-whisper."""
    try:
        from jarvis.voice.stt import FasterWhisperSTT
    except ImportError:
        raise HTTPException(status_code=503, detail="faster-whisper not available")

    suffix = Path(file.filename or "audio.wav").suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        stt = FasterWhisperSTT(model_size="base")
        result = stt.transcribe(tmp_path)
        return STTResponse(
            text=result.text,
            language=result.language,
            language_probability=result.language_probability,
            duration_s=result.duration_s,
            latency_ms=result.latency_ms,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/tts")
async def text_to_speech(req: TTSRequest):
    """Synthesize text to audio (WAV).  Returns the audio file."""
    try:
        from jarvis.voice.tts import GTTSBackend, KokoroBackend, PiperBackend, TTSRouter

        if req.backend == "kokoro":
            backend = KokoroBackend()
        elif req.backend == "piper":
            backend = PiperBackend()
        elif req.backend == "gtts":
            backend = GTTSBackend()
        else:
            backend = TTSRouter()  # type: ignore[assignment]

        suffix = ".mp3" if req.backend == "gtts" else ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            out_path = tmp.name

        if hasattr(backend, "synthesize_to_file"):
            success = backend.synthesize_to_file(req.text, out_path, language=req.language)
        else:
            raise HTTPException(status_code=503, detail="No TTS backend available")

        if not success:
            raise HTTPException(status_code=500, detail="TTS synthesis failed")

        media_type = "audio/mpeg" if suffix == ".mp3" else "audio/wav"
        return FileResponse(out_path, media_type=media_type, filename=f"tts{suffix}")

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
