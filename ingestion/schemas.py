from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ChunkMetadata(BaseModel):
    file_path: str = Field(..., description="Absolute path to source document")
    filename: str = Field(..., description="Filename without path")
    chunk_index: int = Field(..., ge=0, description="0-based chunk index")
    tokens: int = Field(..., gt=0, le=8192, description="Token count (must fit in context)")
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())

    file_size: int | None = Field(None, ge=0, description="File size in bytes")
    file_type: str | None = Field(None, description="MIME type or extension")
    language: str | None = Field("unknown", description="Detected language")

    @field_validator('file_path')
    @classmethod
    def validate_file_path(cls, v: str) -> str:
        path = Path(v)
        if not path.is_absolute():
            raise ValueError(f"file_path must be absolute: {v}")
        return str(path)

    @field_validator('tokens')
    @classmethod
    def validate_token_limit(cls, v: int) -> int:
        if v > 8192:
            raise ValueError(f"Chunk too large: {v} tokens (max: 8192)")
        return v

    @field_validator('timestamp')
    @classmethod
    def validate_timestamp(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v)
        except ValueError:
            raise ValueError(f"Invalid timestamp format: {v} (use ISO 8601)")
        return v


class DocumentChunk(BaseModel):
    text: str = Field(..., min_length=1, max_length=100000, description="Chunk content")
    metadata: ChunkMetadata
    embedding: list[float] | None = Field(None, description="Vector embedding")

    @field_validator('text')
    @classmethod
    def validate_text_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Chunk text cannot be empty or whitespace-only")
        return v

    @field_validator('embedding')
    @classmethod
    def validate_embedding_dimension(cls, v: list[float] | None) -> list[float] | None:
        if v is not None and len(v) not in (384, 1024):
            raise ValueError(f"Invalid embedding dimension: {len(v)} (expected 384 or 1024)")
        return v

    def dict_for_storage(self) -> dict[str, Any]:
        """Convert to storage format compatible with legacy code expecting 'content' key."""
        return {
            'content': self.text,  # Legacy systems expect 'content' not 'text'
            'tokens': self.metadata.tokens,
            'metadata': {
                'filepath': self.metadata.file_path,
                'filename': self.metadata.filename,
                'source': self.metadata.file_path
            }
        }


class QueryFilter(BaseModel):
    file_path_pattern: str | None = Field(None, description="Glob pattern (e.g., '*.md')")
    file_types: list[str] | None = Field(None, description="Filter by file extensions")
    date_from: str | None = Field(None, description="ISO timestamp lower bound")
    date_to: str | None = Field(None, description="ISO timestamp upper bound")
    min_tokens: int | None = Field(None, ge=0, description="Minimum chunk size")
    max_tokens: int | None = Field(None, le=8192, description="Maximum chunk size")
    languages: list[str] | None = Field(None, description="Filter by language codes")

    @field_validator('date_from', 'date_to')
    @classmethod
    def validate_dates(cls, v: str | None) -> str | None:
        if v is not None:
            try:
                datetime.fromisoformat(v)
            except ValueError:
                raise ValueError(f"Invalid date format: {v} (use ISO 8601)")
        return v


class AdvancedQuery(BaseModel):
    query: str = Field(..., min_length=1, description="Semantic search query")
    top_k: int = Field(5, ge=1, le=100, description="Number of results")
    filters: QueryFilter | None = Field(None, description="Metadata filters")
    boost: dict[str, float] | None = Field(None, description="Per-file relevance boost")
    use_reranker: bool = Field(True, description="Enable cross-encoder reranking")
    use_hybrid: bool = Field(True, description="Combine vector + keyword search")

    @field_validator('boost')
    @classmethod
    def validate_boost_values(cls, v: dict[str, float] | None) -> dict[str, float] | None:
        if v is not None:
            for file_path, boost_factor in v.items():
                if boost_factor <= 0:
                    raise ValueError(f"Boost factor must be positive: {file_path}={boost_factor}")
        return v


class IndexStats(BaseModel):
    total_documents: int = Field(..., ge=0)
    total_chunks: int = Field(..., ge=0)
    total_tokens: int = Field(..., ge=0)
    storage_size_mb: float = Field(..., ge=0)
    dimension: int = Field(384, description="Embedding dimension")
    unique_files: list[str] = Field(default_factory=list)
    oldest_document: str | None = Field(None, description="Timestamp of oldest doc")
    newest_document: str | None = Field(None, description="Timestamp of newest doc")
