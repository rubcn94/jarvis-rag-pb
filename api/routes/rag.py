"""RAG endpoints: /ingest and /search."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, UploadFile

from api.schemas import IngestRequest, IngestResponse, SearchRequest, SearchResponse, SearchResult

router = APIRouter(tags=["rag"])


@router.post("/ingest", response_model=IngestResponse)
async def ingest(req: IngestRequest):
    """Ingest a document into the RAG index."""
    try:
        from rag_pipeline import RAGPipeline
        pipeline = RAGPipeline()
        result = pipeline.ingest(req.source, metadata=req.metadata)
        chunks = result.get("chunks_added", 0) if isinstance(result, dict) else 0
        return IngestResponse(success=True, chunks_added=chunks, source=req.source)
    except ImportError:
        raise HTTPException(status_code=503, detail="RAG pipeline not available")
    except Exception as exc:
        return IngestResponse(success=False, source=req.source, error=str(exc))


@router.post("/ingest/file", response_model=IngestResponse)
async def ingest_file(file: UploadFile):
    """Upload and ingest a file directly."""
    import tempfile
    from pathlib import Path

    try:
        suffix = Path(file.filename or "upload").suffix or ".txt"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        from rag_pipeline import RAGPipeline
        pipeline = RAGPipeline()
        result = pipeline.ingest(tmp_path)
        chunks = result.get("chunks_added", 0) if isinstance(result, dict) else 0
        return IngestResponse(success=True, chunks_added=chunks, source=file.filename or tmp_path)
    except ImportError:
        raise HTTPException(status_code=503, detail="RAG pipeline not available")
    except Exception as exc:
        return IngestResponse(success=False, source=file.filename or "", error=str(exc))


@router.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest):
    """Search the RAG index."""
    try:
        from rag_pipeline import RAGPipeline
        pipeline = RAGPipeline()
        raw = pipeline.query(req.query, top_k=req.top_k)
        results = [
            SearchResult(
                content=r.get("content", ""),
                score=r.get("score", 0.0),
                source=r.get("source"),
                metadata=r.get("metadata", {}),
            )
            for r in (raw if isinstance(raw, list) else [])
            if r.get("score", 0.0) >= req.threshold
        ]
        return SearchResponse(results=results, query=req.query, total=len(results))
    except ImportError:
        raise HTTPException(status_code=503, detail="RAG pipeline not available")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
