"""JARVIS FastAPI application — Phase 5 + 6 + 7.

Run:
    uvicorn api.main:app --reload --port 8000

Endpoints:
    POST /query                    — single-turn LangGraph query
    WS   /query/stream             — streaming WebSocket
    POST /ingest                   — ingest document into RAG
    POST /ingest/file              — upload + ingest file
    POST /search                   — RAG semantic search
    POST /voice/stt                — speech-to-text (faster-whisper)
    POST /voice/tts                — text-to-speech (Kokoro/Piper/gTTS)
    GET  /tools                    — list registered tools
    POST /tools/call               — execute a tool
    GET  /health                   — health check
    GET  /observability/metrics    — query metrics (latency, tokens, routes)
    GET  /observability/tracing/status — Langfuse config status

Auth:         API key via X-API-Key header (JARVIS_API_KEY env; empty = disabled).
Rate limit:   Per-IP sliding window (JARVIS_RATE_LIMIT env; 0 = disabled).
"""
from __future__ import annotations

import logging
import os
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes import observability, query, rag, tools, voice
from api.schemas import HealthResponse

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
logger = logging.getLogger("jarvis.api")

app = FastAPI(
    title="JARVIS API",
    version="1.0.0",
    description="Local AI assistant — LangGraph + RAG + MCP tools",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ---------------------------------------------------------------------------
# CORS (permissive for local desktop app; tighten in production)
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Optional API key auth
# ---------------------------------------------------------------------------
_API_KEY = os.getenv("JARVIS_API_KEY", "")

# ---------------------------------------------------------------------------
# Optional IP-based rate limiting (sliding window, no deps)
# ---------------------------------------------------------------------------
_RATE_LIMIT = int(os.getenv("JARVIS_RATE_LIMIT", "0"))  # requests/min; 0 = off
_rate_windows: dict[str, deque] = defaultdict(lambda: deque())


def _check_rate_limit(ip: str) -> bool:
    """Return True if the request is allowed.  Mutates _rate_windows."""
    if not _RATE_LIMIT:
        return True
    now = time.monotonic()
    window = _rate_windows[ip]
    cutoff = now - 60.0
    while window and window[0] < cutoff:
        window.popleft()
    if len(window) >= _RATE_LIMIT:
        return False
    window.append(now)
    return True


@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    if _API_KEY and request.url.path not in ("/health", "/docs", "/redoc", "/openapi.json"):
        key = request.headers.get("X-API-Key", "")
        if key != _API_KEY:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Invalid or missing API key"},
            )
    return await call_next(request)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    if not _check_rate_limit(ip):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": f"Rate limit exceeded: max {_RATE_LIMIT} req/min"},
            headers={"Retry-After": "60"},
        )
    return await call_next(request)


# ---------------------------------------------------------------------------
# Request timing
# ---------------------------------------------------------------------------
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    t0 = time.monotonic()
    response = await call_next(request)
    response.headers["X-Process-Time-Ms"] = f"{(time.monotonic() - t0) * 1000:.1f}"
    return response


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(query.router)
app.include_router(rag.router)
app.include_router(voice.router)
app.include_router(tools.router)
app.include_router(observability.router)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/health", response_model=HealthResponse, tags=["meta"])
def health():
    """Return service status and available provider list."""
    llm_providers: list[str] = []
    tts_backends: list[str] = []

    try:
        from jarvis.llm import LLMRouter
        llm_providers = LLMRouter.default().available_providers()
    except Exception:
        pass

    try:
        from jarvis.voice.tts import TTSRouter
        tts_backends = TTSRouter().available_backends()
    except Exception:
        pass

    return HealthResponse(
        status="ok",
        version="1.0.0",
        llm_providers=llm_providers,
        tts_backends=tts_backends,
    )


@app.on_event("startup")
def startup():
    logger.info("JARVIS API starting up…")
    from api.deps import get_graph_app
    get_graph_app()  # warm up LangGraph app
    logger.info("LangGraph warmed up. API ready.")
