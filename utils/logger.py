"""Logging utilities for RAG pipeline."""
import json
import logging
from datetime import datetime
from pathlib import Path


class RAGLogger:
    """Logger with token tracking and performance metrics."""

    def __init__(self, log_dir: str = "logs", debug: bool = False):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)

        # Setup file logger
        self.logger = logging.getLogger("efficient_rag")
        self.logger.setLevel(logging.DEBUG if debug else logging.INFO)

        # File handler with UTF-8 encoding
        fh = logging.FileHandler(self.log_dir / "rag.log", encoding='utf-8')
        fh.setLevel(logging.DEBUG)

        # Console handler with UTF-8 encoding
        import sys
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.INFO)
        # Force UTF-8 for Windows console
        if hasattr(sys.stdout, 'reconfigure'):
            try:
                sys.stdout.reconfigure(encoding='utf-8')
            except Exception:
                pass  # Fallback if reconfigure fails

        # Formatter
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        fh.setFormatter(formatter)
        ch.setFormatter(formatter)

        self.logger.addHandler(fh)
        self.logger.addHandler(ch)

        # Metrics tracking
        self.metrics_file = self.log_dir / "metrics.jsonl"

    def log_query(self, query: str, retrieved: int, tokens_used: int,
                  latency_ms: float, response_preview: str = ""):
        """Log query metrics."""
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "query": query[:100],  # Truncate for privacy
            "chunks_retrieved": retrieved,
            "tokens_used": tokens_used,
            "latency_ms": latency_ms,
            "response_preview": response_preview[:200]
        }

        with open(self.metrics_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(metrics) + "\n")

        self.logger.info(
            f"Query processed | Chunks: {retrieved} | Tokens: {tokens_used} | "
            f"Latency: {latency_ms:.2f}ms"
        )

    def log_ingestion(self, file: str, chunks: int, tokens: int):
        """Log document ingestion."""
        self.logger.info(f"Ingested {file} | Chunks: {chunks} | Tokens: {tokens}")

    def debug(self, msg: str):
        """Debug logging."""
        self.logger.debug(msg)

    def info(self, msg: str):
        """Info logging."""
        self.logger.info(msg)

    def error(self, msg: str):
        """Error logging."""
        self.logger.error(msg)
