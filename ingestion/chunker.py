"""Intelligent text chunking with token awareness."""
import logging
from datetime import datetime
from pathlib import Path

from ingestion.schemas import ChunkMetadata, DocumentChunk
from utils.token_counter import TokenCounter

logger = logging.getLogger(__name__)


class Chunker:
    """Token-aware text chunker with overlap."""

    def __init__(self, chunk_size: int = 300, overlap: int = 60, model: str = "gpt-4"):
        """
        Initialize chunker.

        Args:
            chunk_size: Target tokens per chunk
            overlap: Token overlap between chunks (20% of chunk_size recommended)
            model: Model for token counting
        """
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.counter = TokenCounter(model)

    def chunk(self, text: str, metadata: dict = None) -> list[DocumentChunk]:
        """
        Split text into validated token-aware chunks.

        Args:
            text: Document text to chunk
            metadata: Document metadata (must include 'filepath')

        Returns:
            List of validated DocumentChunk objects

        Raises:
            ValueError: If metadata is invalid or chunks exceed token limits
        """
        chunks = []
        metadata = metadata or {}

        # Extract file info from metadata (Elasticsearch-style strict validation)
        file_path = metadata.get('filepath', 'unknown')
        if file_path != 'unknown':
            path_obj = Path(file_path)
            filename = path_obj.name
            file_size = path_obj.stat().st_size if path_obj.exists() else None
            file_type = path_obj.suffix.lstrip('.')
        else:
            filename = 'unknown'
            file_size = None
            file_type = 'unknown'

        # Split by paragraphs first for better semantic boundaries
        paragraphs = text.split("\n\n")
        current_chunk = []
        current_tokens = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            para_tokens = self.counter.count(para)

            # If single paragraph exceeds chunk size, split it
            if para_tokens > self.chunk_size:
                # Save current chunk if exists
                if current_chunk:
                    validated_chunk = self._create_validated_chunk(
                        "\n\n".join(current_chunk),
                        len(chunks),
                        file_path,
                        filename,
                        file_size,
                        file_type
                    )
                    if validated_chunk:
                        chunks.append(validated_chunk)
                    current_chunk = []
                    current_tokens = 0

                # Split oversized paragraph
                sub_chunks = self.counter.split_by_tokens(
                    para,
                    self.chunk_size,
                    self.overlap
                )
                for sub in sub_chunks:
                    validated_chunk = self._create_validated_chunk(
                        sub, len(chunks), file_path, filename, file_size, file_type
                    )
                    if validated_chunk:
                        chunks.append(validated_chunk)

            # Add paragraph to current chunk
            elif current_tokens + para_tokens > self.chunk_size:
                # Save current chunk
                validated_chunk = self._create_validated_chunk(
                    "\n\n".join(current_chunk),
                    len(chunks),
                    file_path,
                    filename,
                    file_size,
                    file_type
                )
                if validated_chunk:
                    chunks.append(validated_chunk)

                # Start new chunk with overlap
                if self.overlap > 0 and current_chunk:
                    # Keep last paragraph for overlap if it fits
                    last_para = current_chunk[-1]
                    last_tokens = self.counter.count(last_para)
                    if last_tokens <= self.overlap:
                        current_chunk = [last_para, para]
                        current_tokens = last_tokens + para_tokens
                    else:
                        current_chunk = [para]
                        current_tokens = para_tokens
                else:
                    current_chunk = [para]
                    current_tokens = para_tokens
            else:
                current_chunk.append(para)
                current_tokens += para_tokens

        # Add final chunk
        if current_chunk:
            validated_chunk = self._create_validated_chunk(
                "\n\n".join(current_chunk),
                len(chunks),
                file_path,
                filename,
                file_size,
                file_type
            )
            if validated_chunk:
                chunks.append(validated_chunk)

        return chunks

    def _create_validated_chunk(
        self,
        content: str,
        chunk_index: int,
        file_path: str,
        filename: str,
        file_size: int,
        file_type: str
    ) -> DocumentChunk:
        """Create and validate chunk with Pydantic schema.

        Similar to Elasticsearch dynamic:strict - rejects invalid data.

        Args:
            content: Chunk text
            chunk_index: 0-based chunk number
            file_path: Source file path
            filename: Source filename
            file_size: File size in bytes
            file_type: File extension

        Returns:
            Validated DocumentChunk or None if validation fails
        """
        try:
            tokens = self.counter.count(content)

            # Create metadata
            chunk_metadata = ChunkMetadata(
                file_path=file_path,
                filename=filename,
                chunk_index=chunk_index,
                tokens=tokens,
                file_size=file_size,
                file_type=file_type,
                timestamp=datetime.now().isoformat()
            )

            # Create and validate chunk
            chunk = DocumentChunk(
                text=content,
                metadata=chunk_metadata
            )

            return chunk

        except ValueError as e:
            logger.warning(f"Chunk validation failed: {e}. Skipping chunk {chunk_index}")
            return None
