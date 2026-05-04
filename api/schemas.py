"""Pydantic request/response schemas for the JARVIS API."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------

class QueryRequest(BaseModel):
    text: str = Field(..., min_length=1, description="User message")
    thread_id: str = Field(default="default", description="Conversation thread ID")
    stream: bool = Field(default=False, description="Return SSE stream instead of full response")


class QueryResponse(BaseModel):
    response: str
    intent: str | None = None
    route: str | None = None
    thread_id: str
    latency_ms: float = 0.0


# ---------------------------------------------------------------------------
# Ingest
# ---------------------------------------------------------------------------

class IngestRequest(BaseModel):
    source: str = Field(..., description="File path or URL to ingest")
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestResponse(BaseModel):
    success: bool
    chunks_added: int = 0
    source: str
    error: str | None = None


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)
    threshold: float = Field(default=0.0, ge=0.0, le=1.0)


class SearchResult(BaseModel):
    content: str
    score: float
    source: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    results: list[SearchResult]
    query: str
    total: int


# ---------------------------------------------------------------------------
# Memory
# ---------------------------------------------------------------------------

class MemoryResponse(BaseModel):
    thread_id: str
    history: list[dict[str, str]]
    total_turns: int


# ---------------------------------------------------------------------------
# Voice
# ---------------------------------------------------------------------------

class STTResponse(BaseModel):
    text: str
    language: str
    language_probability: float
    duration_s: float
    latency_ms: float


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    language: str = Field(default="es")
    backend: str | None = Field(default=None, description="Force backend: kokoro|piper|gtts")


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

class ToolInfo(BaseModel):
    name: str
    description: str
    server: str
    inputSchema: dict[str, Any]


class ToolsResponse(BaseModel):
    tools: list[ToolInfo]
    servers: list[str]


class ToolCallRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolCallResponse(BaseModel):
    result: Any
    tool_name: str
    success: bool
    error: str | None = None


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
    llm_providers: list[str] = Field(default_factory=list)
    tts_backends: list[str] = Field(default_factory=list)
