"""Main RAG pipeline orchestrator with hybrid search + reranking."""
import time
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from ingestion import Chunker, DocumentLoader
from llm import ContextOptimizer, LLMClient
from retrieval import (
    BGE_AVAILABLE,
    QDRANT_AVAILABLE,
    BGEM3Embedder,
    Embedder,
    QueryExpander,
    Reranker,
    VectorStore,
)

try:
    from retrieval import QdrantStore
except Exception:
    QdrantStore = None  # type: ignore[assignment,misc]
from utils import RAGLogger, TokenCounter

# Lazy import to avoid circular dependency
if TYPE_CHECKING:
    from jarvis.security import PermissionLevel, SecurityManager


class RAGPipeline:
    """Complete RAG pipeline with hybrid search, reranking, and query expansion."""

    def __init__(self,
                 embedding_model: str = "all-MiniLM-L6-v2",
                 llm_provider: str = "ollama",
                 llm_model: str = "llama3.2:3b",
                 api_key: str | None = None,
                 chunk_size: int = 700,
                 chunk_overlap: int = 70,
                 store_dir: str = "vectorstore",
                 cache_dir: str = "cache",
                 log_dir: str = "logs",
                 debug: bool = False,
                 use_hybrid: bool = True,
                 use_reranker: bool = True,
                 use_expansion: bool = True,
                 # --- Phase 1: backend selection ---
                 vector_backend: str = "faiss",       # "faiss" | "qdrant"
                 embedding_backend: str = "auto",     # "auto" | "minilm" | "bge-m3"
                 reranker_model: str = "multilingual", # "multilingual" | "default"
                 qdrant_host: str = "localhost",
                 qdrant_port: int = 6333,
                 # --- Performance optimization ---
                 max_workers: int = 4,                # Parallel file processing workers
                 gpu_device: str = "auto",            # "auto" | "cuda" | "cpu" | "mps"
                 quantize_embeddings: bool = False,   # INT8 quantization for speed
                 # -----------------------------------
                 security_manager: Optional['SecurityManager'] = None,
                 permission_level: 'PermissionLevel' = None):
        """Initialize RAG pipeline.

        Args:
            vector_backend:    "faiss" (default, no Docker) or "qdrant" (Phase 1 target).
            embedding_backend: "auto" picks BGE-M3 if installed, else MiniLM.
                               "bge-m3" requires FlagEmbedding.  "minilm" forces legacy.
            reranker_model:    "multilingual" (bge-reranker-v2-m3, ES+EN) or "default" (EN).
            max_workers:       Number of parallel workers for file processing (default 4).
            gpu_device:        Device for embeddings: "auto", "cuda", "cpu", "mps".
            quantize_embeddings: Use INT8 quantization (~2x faster, slight quality loss).
            security_manager:  Optional SecurityManager. Creates default NORMAL if None.
        """

        # Components
        self.embedding_model = embedding_model
        self.vector_backend = vector_backend
        self.embedding_backend = embedding_backend
        self.reranker_model = reranker_model
        self.qdrant_host = qdrant_host
        self.qdrant_port = qdrant_port
        self.max_workers = max_workers
        self.gpu_device = gpu_device
        self.quantize_embeddings = quantize_embeddings
        self._embedder = None  # Lazy initialization
        self.chunker = Chunker(chunk_size, chunk_overlap, llm_model)
        self.optimizer = ContextOptimizer(llm_model)
        self.llm_provider = llm_provider
        self.llm_model = llm_model
        self.api_key = api_key
        self.cache_dir = cache_dir
        self._llm = None  # Lazy initialization
        self.logger = RAGLogger(log_dir, debug)
        self.counter = TokenCounter(llm_model)

        # Vector store needs embedder dimension, so we need special handling
        self.store_dir = store_dir
        self._vector_store = None

        # NEW: Advanced retrieval components
        self._reranker = None  # Lazy load
        self.query_expander = QueryExpander()
        self.use_hybrid = use_hybrid
        self.use_reranker = use_reranker
        self.use_expansion = use_expansion

        # SECURITY: Initialize SecurityManager (lazy import)
        if security_manager is None:
            from jarvis.security import PermissionLevel as PL
            from jarvis.security import SecurityManager
            perm_level = permission_level or PL.NORMAL
            self.security = SecurityManager(
                permission_level=perm_level,
                use_persistent_audit=True
            )
        else:
            self.security = security_manager

        self.logger.info(f"Security enabled: {self.security.permission_level.name}")

    @property
    def reranker(self):
        """Lazy-load reranker."""
        if self._reranker is None and self.use_reranker:
            self._reranker = Reranker(self.reranker_model)
        return self._reranker

    @property
    def embedder(self):
        """Lazy-load embedder — BGE-M3 if available and requested, else MiniLM."""
        if self._embedder is None:
            backend = self.embedding_backend
            use_bge = (backend == "bge-m3") or (backend == "auto" and BGE_AVAILABLE)
            if use_bge:
                try:
                    self._embedder = BGEM3Embedder(
                        use_fp16=True,
                        cache_size=10000,
                        quantize_int8=self.quantize_embeddings,
                        device=self.gpu_device
                    )
                    self.logger.info("Embedder: BGE-M3 (1024d, dense+sparse)")
                except Exception as exc:
                    self.logger.warning(f"BGE-M3 failed ({exc}), falling back to MiniLM")
                    self._embedder = Embedder(self.embedding_model, cache_size=10000)
            else:
                self._embedder = Embedder(self.embedding_model, cache_size=10000)
                self.logger.info(f"Embedder: MiniLM ({self._embedder.dimension}d)")
        return self._embedder

    @property
    def vector_store(self):
        """Lazy-load vector store — Qdrant or FAISS based on vector_backend."""
        if self._vector_store is None:
            if self.vector_backend == "qdrant":
                if not QDRANT_AVAILABLE or QdrantStore is None:
                    self.logger.warning(
                        "qdrant-client not installed, falling back to FAISS. "
                        "Run: pip install qdrant-client>=1.12.0"
                    )
                    self._init_faiss_store()
                else:
                    try:
                        self._vector_store = QdrantStore(
                            host=self.qdrant_host,
                            port=self.qdrant_port,
                        )
                        self._vector_store.load()
                        self.logger.info("Vector store: Qdrant")
                    except Exception as exc:
                        self.logger.warning(
                            f"Qdrant unavailable ({exc}), falling back to FAISS. "
                            "Start with: docker compose up -d qdrant"
                        )
                        self._init_faiss_store()
            else:
                self._init_faiss_store()
        return self._vector_store

    def _init_faiss_store(self) -> None:
        if VectorStore is None:
            raise ImportError(
                "faiss-cpu o rank-bm25 no están instalados.\n"
                "Ejecuta:  pip install faiss-cpu rank-bm25\n"
                "O bien:   pip install -r requirements_minimal.txt"
            )
        self._vector_store = VectorStore(self.embedder.dimension, self.store_dir)
        if self._vector_store.load():
            stats = self._vector_store.stats()
            self.logger.info(f"Vector store: FAISS ({stats['total_chunks']} chunks)")
        else:
            self.logger.info("Vector store: FAISS (empty)")

    def ingest(self, file_paths: list[str], save: bool = True, progress_callback=None):
        """
        Ingest documents into vector store with security validation.
        OPTIMIZED: Parallel processing + batched embeddings + progress tracking.

        Args:
            file_paths: List of file paths to ingest
            save: Save vector store after ingestion
            progress_callback: Optional callback(current, total, message) for progress updates
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed

        total_chunks = 0
        total_tokens = 0
        failed_files = []
        skipped_security = []

        # === PHASE 1: Parallel file loading & chunking ===
        def process_file(file_path):
            """Process single file: security check + load + chunk."""
            try:
                # SECURITY: Validate file access BEFORE processing
                from jarvis.security import Permission
                allowed, reason = self.security.is_allowed(file_path, Permission.READ)

                if not allowed:
                    self.logger.info(f"[SECURITY] Denied: {file_path} - {reason}")
                    return None, ("security", file_path, reason)

                # Check file size limits
                path_obj = Path(file_path)
                if path_obj.exists():
                    suffix = path_obj.suffix.lower()
                    # Determine category based on extension
                    category = "documents"
                    if suffix in ['.py', '.js', '.ts', '.java', '.c', '.cpp']:
                        category = "code"
                    elif suffix in ['.json', '.yaml', '.yml', '.csv']:
                        category = "data"

                    if self.security.is_file_too_large(path_obj, category):
                        self.logger.info(f"[SECURITY] File too large: {file_path}")
                        return None, ("security", file_path, "File exceeds size limit")

                self.logger.info(f"Processing: {file_path}")

                # Load and preprocess
                text = DocumentLoader.load(file_path)
                text = DocumentLoader.preprocess(text)

                # Skip if empty after preprocessing
                if not text.strip():
                    self.logger.info(f"Skipping empty file: {file_path}")
                    return None, ("failed", file_path, "Empty after preprocessing")

                # Chunk
                file_path_obj = Path(file_path)
                metadata = {
                    "source": file_path,
                    "filename": file_path_obj.name,
                    "filepath": str(file_path_obj.resolve())
                }
                chunks = self.chunker.chunk(text, metadata)

                if not chunks:
                    self.logger.info(f"No chunks generated: {file_path}")
                    return None, ("failed", file_path, "No chunks generated")

                return chunks, ("success", file_path)

            except Exception as e:
                self.logger.error(f"Failed to process {file_path}: {str(e)}")
                return None, ("failed", file_path, str(e))

        # Process files in parallel (configurable workers)
        all_chunks = []
        processed = 0
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(process_file, fp): fp for fp in file_paths}

            for future in as_completed(futures):
                processed += 1
                if progress_callback:
                    progress_callback(processed, len(file_paths), f"Cargando archivos...")

                chunks, status = future.result()
                status_type, file_path = status[0], status[1]

                if status_type == "security":
                    skipped_security.append((status[1], status[2]))
                elif status_type == "failed":
                    failed_files.append((status[1], status[2]))
                elif status_type == "success" and chunks:
                    all_chunks.extend(chunks)

        if not all_chunks:
            if save:
                self.vector_store.save()
            return {
                "chunks": 0,
                "tokens": 0,
                "failed": len(failed_files),
                "failed_files": failed_files,
                "skipped_security": skipped_security
            }

        # === PHASE 2: Batched embedding generation ===
        if progress_callback:
            progress_callback(len(file_paths), len(file_paths), f"Generando embeddings...")

        # Handle both DocumentChunk objects and legacy dicts
        if hasattr(all_chunks[0], 'text'):
            # New validated DocumentChunk objects
            contents = [c.text for c in all_chunks]
            embeddings = self.embedder.embed_batch(contents)

            # Convert to storage format
            storage_chunks = [c.dict_for_storage() for c in all_chunks]
            self.vector_store.add(embeddings, storage_chunks)

            total_chunks = len(all_chunks)
            total_tokens = sum(c.metadata.tokens for c in all_chunks)
        else:
            # Legacy dict format
            contents = [c["content"] for c in all_chunks]
            embeddings = self.embedder.embed_batch(contents)
            self.vector_store.add(embeddings, all_chunks)

            total_chunks = len(all_chunks)
            total_tokens = sum(c["tokens"] for c in all_chunks)

        # === PHASE 3: Save once at the end ===
        if save:
            if progress_callback:
                progress_callback(len(file_paths), len(file_paths), f"Guardando...")
            self.vector_store.save()
            self.logger.info(f"Saved vector store: {total_chunks} total chunks")

        # Log failed files if any
        if failed_files:
            self.logger.info(f"Failed to process {len(failed_files)} files")
            for path, error in failed_files:
                self.logger.info(f"  - {Path(path).name}: {error}")

        # Log security-blocked files
        if skipped_security:
            self.logger.info(f"[SECURITY] Skipped {len(skipped_security)} files due to security")
            for path, reason in skipped_security:
                self.logger.info(f"  - {Path(path).name}: {reason}")

        return {
            "chunks": total_chunks,
            "tokens": total_tokens,
            "failed": len(failed_files),
            "failed_files": failed_files,
            "security_blocked": len(skipped_security),
            "security_blocked_files": skipped_security
        }

    @property
    def llm(self):
        """Lazy-load LLM client only when needed."""
        if self._llm is None:
            self._llm = LLMClient(self.llm_provider, self.llm_model,
                                  self.api_key, self.cache_dir)
        return self._llm

    def query(self,
              question: str,
              top_k: int = 5,
              context_budget: int = 1500,
              temperature: float = 0.0,
              max_response_tokens: int = 500,
              similarity_threshold: float | None = None,
              use_cache: bool = True,
              debug: bool = False,
              force_llm_response: bool = False,
              conversation_history: list[dict] | None = None) -> dict:
        """
        Query the RAG system with hybrid search + reranking + expansion.

        Args:
            question: User question
            top_k: Number of chunks to retrieve (after reranking)
            context_budget: Max tokens for context (strict)
            temperature: LLM temperature
            max_response_tokens: Max tokens in response
            similarity_threshold: Optional similarity filter
            use_cache: Use LLM response cache
            debug: Return debug information
            force_llm_response: If True, always use LLM even without relevant context

        Returns:
            {
                "answer": str,
                "chunks_retrieved": int,
                "chunks_used": int,
                "tokens_context": int,
                "tokens_total": int,
                "latency_ms": float,
                "cached": bool,
                "retrieval_method": str  # NEW: "hybrid" or "vector"
            }
        """
        start_time = time.time()

        # STEP 1: Query Expansion (si está activado)
        query_text = question
        if self.use_expansion:
            query_text = self.query_expander.expand(question)
            if debug:
                self.logger.debug(f"Expanded query: {query_text}")

        # STEP 2: Generate query embedding
        query_embedding = self.embedder.embed(query_text)

        # STEP 3: Retrieve chunks (híbrido si está activado)
        retrieval_k = top_k * 4 if self.use_reranker else top_k  # Recuperar más para reranking

        if self.use_hybrid:
            retrieved = self.vector_store.search_hybrid(
                query_embedding,
                query_text,
                k=retrieval_k,
                alpha=0.7,  # 70% vector, 30% BM25
                threshold=similarity_threshold
            )
            retrieval_method = "hybrid"
        else:
            retrieved = self.vector_store.search(
                query_embedding,
                k=retrieval_k,
                threshold=similarity_threshold
            )
            retrieval_method = "vector"

        if not retrieved:
            # Si force_llm_response=True, usar LLM sin contexto RAG
            if force_llm_response:
                # Crear prompt sin contexto RAG (conversación normal)
                messages = [
                    {"role": "system", "content": "Eres JARVIS, un asistente de inteligencia artificial útil y conversacional. Responde SIEMPRE en español de forma natural, clara y concisa. Sé amigable y profesional."}
                ]

                # Agregar historial conversacional si está disponible
                if conversation_history:
                    messages.extend(conversation_history)

                # Agregar pregunta actual
                messages.append({"role": "user", "content": question})

                # Generar respuesta
                result = self.llm.generate(
                    messages,
                    temperature=temperature,
                    max_tokens=max_response_tokens,
                    use_cache=use_cache
                )

                latency_ms = (time.time() - start_time) * 1000

                return {
                    "answer": result["response"],
                    "chunks_retrieved": 0,
                    "chunks_used": 0,
                    "tokens_context": 0,
                    "tokens_total": result["tokens_used"],
                    "latency_ms": latency_ms,
                    "cached": result["cached"],
                    "retrieval_method": "llm_only",
                    "no_rag_context": True  # Indicador de que no se usó contexto RAG
                }
            else:
                # Comportamiento original: devolver mensaje de "no encontrado"
                return {
                    "answer": "No relevant information found in the knowledge base.",
                    "chunks_retrieved": 0,
                    "chunks_used": 0,
                    "tokens_context": 0,
                    "tokens_total": 0,
                    "latency_ms": (time.time() - start_time) * 1000,
                    "cached": False,
                    "retrieval_method": retrieval_method
                }

        # STEP 4: Reranking (si está activado)
        if self.use_reranker and self.reranker and len(retrieved) > top_k:
            retrieved = self.reranker.rerank(question, retrieved, top_k=top_k)
            if debug:
                self.logger.debug(f"Reranked to top-{top_k} chunks")

        # Optimize context
        context, stats = self.optimizer.optimize(retrieved, context_budget)

        if debug:
            self.logger.debug(f"Context ({stats['tokens_used']} tokens):\n{context}\n")

        # Create prompt
        messages = self.optimizer.create_prompt(context, question)

        # Count tokens
        prompt_tokens = self.counter.count_messages(messages)

        if debug:
            self.logger.debug(f"Prompt tokens: {prompt_tokens}")

        # Generate response
        result = self.llm.generate(
            messages,
            temperature=temperature,
            max_tokens=max_response_tokens,
            use_cache=use_cache
        )

        # Calculate metrics
        latency_ms = (time.time() - start_time) * 1000

        output = {
            "answer": result["response"],
            "chunks_retrieved": stats["chunks_retrieved"],
            "chunks_used": stats["chunks_used"],
            "tokens_context": stats["tokens_used"],
            "tokens_total": result["tokens_used"],
            "latency_ms": latency_ms,
            "cached": result["cached"],
            "retrieval_method": retrieval_method  # NEW: hybrid vs vector
        }

        # Performance logging (categorized by speed)
        if latency_ms < 500:
            perf_category = "FAST"
            log_level = "debug"
        elif latency_ms < 2000:
            perf_category = "NORMAL"
            log_level = "debug"
        else:
            perf_category = "SLOW"
            log_level = "warning"

        perf_msg = (
            f"RAG Query [{perf_category}]: {latency_ms:.0f}ms | "
            f"Retrieved: {stats['chunks_retrieved']} | Used: {stats['chunks_used']} | "
            f"Tokens: {result['tokens_used']} | Cached: {result['cached']}"
        )

        if log_level == "warning":
            self.logger.logger.warning(perf_msg)
        else:
            self.logger.logger.debug(perf_msg)

        # Log
        self.logger.log_query(
            question,
            stats["chunks_retrieved"],
            result["tokens_used"],
            latency_ms,
            result["response"][:100]
        )

        # Sources info (ALWAYS included - user needs to know where info comes from)
        output["sources"] = [
            {
                "filename": c.get("filename", "Unknown"),
                "filepath": c.get("file_path", "Unknown"),
                "similarity": float(d)
            }
            for c, d in retrieved[:stats["chunks_used"]]  # Only used chunks
        ]

        # Debug info
        if debug:
            output["_debug"] = {
                "retrieved_chunks": [
                    {
                        "content": c.get("content", c.get("text", ""))[:200],
                        "distance": d,
                        "filename": c.get("filename", "Unknown"),
                        "filepath": c.get("file_path", "Unknown")
                    }
                    for c, d in retrieved
                ],
                "context_stats": stats
            }

        return output

    def stats(self) -> dict:
        """Get pipeline statistics including security metrics."""
        vector_stats = self.vector_store.stats()
        security_stats = self.security.get_stats()

        return {
            **vector_stats,
            "security": security_stats
        }

    def security_stats(self) -> dict:
        """Get detailed security statistics."""
        return self.security.get_stats()

    def get_audit_log(self, limit: int = 100) -> list[dict]:
        """Get recent security audit log entries.

        Args:
            limit: Maximum number of entries to return

        Returns:
            List of audit log entries
        """
        if self.security.audit_logger:
            return self.security.audit_logger.get_recent_events(limit=limit)
        else:
            return self.security.get_audit_log(limit=limit)

    def clear(self):
        """Clear vector store."""
        self.vector_store.clear()
        self.logger.info("Vector store cleared")

    # === RAG INDEX MANAGEMENT === (Phase 1.1)

    def list_indexed_documents(self) -> list[dict]:
        """List all documents in vector store with metadata.

        Returns:
            List of dicts with document information:
            - file_path: Original file path
            - chunks: Number of chunks
            - tokens: Total tokens
            - first_indexed: Timestamp of first chunk
            - last_indexed: Timestamp of last chunk
        """
        if not hasattr(self.vector_store, 'chunks') or not self.vector_store.chunks:
            return []

        # Group chunks by file_path
        docs_map = {}
        for chunk in self.vector_store.chunks:
            file_path = chunk.get('file_path', 'unknown')

            if file_path not in docs_map:
                docs_map[file_path] = {
                    'file_path': file_path,
                    'chunks': 0,
                    'tokens': 0,
                    'first_indexed': chunk.get('timestamp', ''),
                    'last_indexed': chunk.get('timestamp', '')
                }

            docs_map[file_path]['chunks'] += 1
            docs_map[file_path]['tokens'] += chunk.get('tokens', 0)

            # Update timestamps
            chunk_time = chunk.get('timestamp', '')
            if chunk_time < docs_map[file_path]['first_indexed'] or not docs_map[file_path]['first_indexed']:
                docs_map[file_path]['first_indexed'] = chunk_time
            if chunk_time > docs_map[file_path]['last_indexed']:
                docs_map[file_path]['last_indexed'] = chunk_time

        return list(docs_map.values())

    def delete_document(self, file_path: str) -> dict:
        """Remove document from index by file path.

        Args:
            file_path: Path of document to remove

        Returns:
            Dict with result:
            - success: bool
            - chunks_removed: int
            - error: Optional error message
        """
        try:
            if not hasattr(self.vector_store, 'chunks') or not self.vector_store.chunks:
                return {
                    'success': False,
                    'chunks_removed': 0,
                    'error': 'No documents in index'
                }

            # Find indices of chunks from this document
            indices_to_remove = [
                i for i, chunk in enumerate(self.vector_store.chunks)
                if chunk.get('file_path') == file_path
            ]

            if not indices_to_remove:
                return {
                    'success': False,
                    'chunks_removed': 0,
                    'error': f'Document not found: {file_path}'
                }

            # FAISS doesn't support deletion, so we need to rebuild
            # Keep only chunks we want
            remaining_chunks = [
                chunk for i, chunk in enumerate(self.vector_store.chunks)
                if i not in indices_to_remove
            ]

            chunks_removed = len(indices_to_remove)

            # Rebuild vector store
            if remaining_chunks:
                # Re-embed remaining chunks
                texts = [chunk['text'] for chunk in remaining_chunks]
                new_embeddings = self.embedder.embed(texts)

                # Clear and rebuild
                self.vector_store.clear()
                self.vector_store.add(new_embeddings, remaining_chunks)
                self.vector_store.save()
            else:
                # No chunks left, just clear
                self.vector_store.clear()

            self.logger.info(f"Deleted document: {file_path} ({chunks_removed} chunks)")

            return {
                'success': True,
                'chunks_removed': chunks_removed,
                'error': None
            }

        except Exception as e:
            self.logger.error(f"Error deleting document: {e}")
            return {
                'success': False,
                'chunks_removed': 0,
                'error': str(e)
            }

    def get_index_stats(self) -> dict:
        """Get detailed index statistics.

        Returns:
            Dict with statistics:
            - total_documents: int
            - total_chunks: int
            - total_tokens: int
            - dimension: int
            - unique_files: List[str]
            - storage_size_mb: float (if available)
        """
        docs = self.list_indexed_documents()

        stats = {
            'total_documents': len(docs),
            'total_chunks': sum(doc['chunks'] for doc in docs),
            'total_tokens': sum(doc['tokens'] for doc in docs),
            'dimension': self.vector_store.dimension if hasattr(self.vector_store, 'dimension') else 0,
            'unique_files': [doc['file_path'] for doc in docs]
        }

        # Try to get storage size
        try:
            store_path = Path(self.store_dir)
            if store_path.exists():
                total_size = sum(
                    f.stat().st_size for f in store_path.rglob('*') if f.is_file()
                )
                stats['storage_size_mb'] = total_size / (1024 * 1024)
        except Exception:
            stats['storage_size_mb'] = 0

        return stats

    def clear_index(self) -> dict:
        """Clear all documents from index.

        Returns:
            Dict with result:
            - success: bool
            - chunks_cleared: int
            - error: Optional error message
        """
        try:
            chunks_cleared = len(self.vector_store.chunks) if hasattr(self.vector_store, 'chunks') else 0
            self.clear()

            self.logger.info(f"Cleared index ({chunks_cleared} chunks)")

            return {
                'success': True,
                'chunks_cleared': chunks_cleared,
                'error': None
            }
        except Exception as e:
            self.logger.error(f"Error clearing index: {e}")
            return {
                'success': False,
                'chunks_cleared': 0,
                'error': str(e)
            }

    def reindex_document(self, file_path: str) -> dict:
        """Re-ingest and update document in index.

        Args:
            file_path: Path to document to reindex

        Returns:
            Dict with result:
            - success: bool
            - chunks_added: int
            - chunks_removed: int
            - error: Optional error message
        """
        try:
            # First, delete existing version
            delete_result = self.delete_document(file_path)
            chunks_removed = delete_result.get('chunks_removed', 0)

            # Then, re-ingest
            ingest_result = self.ingest([file_path], save=True)
            chunks_added = len(ingest_result.get('chunks', []))

            self.logger.info(f"Reindexed document: {file_path} (removed: {chunks_removed}, added: {chunks_added})")

            return {
                'success': True,
                'chunks_added': chunks_added,
                'chunks_removed': chunks_removed,
                'error': None
            }

        except Exception as e:
            self.logger.error(f"Error reindexing document: {e}")
            return {
                'success': False,
                'chunks_added': 0,
                'chunks_removed': 0,
                'error': str(e)
            }

    def advanced_query(self, query_dict: dict) -> dict:
        """Execute advanced query with filters and boosting (Elasticsearch-inspired).

        Args:
            query_dict: AdvancedQuery dict with:
                - query: str (semantic search query)
                - top_k: int (results to return)
                - filters: QueryFilter dict (metadata filters)
                - boost: dict[file_path -> boost_factor]
                - use_reranker: bool
                - use_hybrid: bool

        Returns:
            Dict with filtered and boosted results

        Example:
            results = rag.advanced_query({
                "query": "security authentication",
                "top_k": 10,
                "filters": {
                    "file_path_pattern": "*.md",
                    "min_tokens": 100,
                    "date_from": "2026-01-01T00:00:00"
                },
                "boost": {
                    "README.md": 2.0,
                    "SECURITY.md": 1.5
                },
                "use_reranker": True
            })
        """
        from datetime import datetime
        from fnmatch import fnmatch

        from ingestion.schemas import AdvancedQuery

        # Validate query with Pydantic
        try:
            validated_query = AdvancedQuery(**query_dict)
        except Exception as e:
            return {'error': f"Invalid query: {e}", 'results': []}

        # Step 1: Semantic search (get candidates)
        query_text = validated_query.query
        candidate_k = validated_query.top_k * 5  # Get more candidates for filtering

        # Generate query embedding
        query_embedding = self.embedder.embed([query_text])[0]

        # Search vector store
        candidates = self.vector_store.search(
            query_embedding,
            k=min(candidate_k, len(self.vector_store.chunks))
        )

        # Step 2: Apply metadata filters (similar to Elasticsearch bool query)
        filtered_chunks = []
        filters = validated_query.filters

        for chunk_dict, score in candidates:
            # Add score to chunk for later use
            chunk = dict(chunk_dict)
            chunk['score'] = score

            # Apply file_path_pattern filter
            if filters and filters.file_path_pattern:
                if not fnmatch(chunk.get('file_path', ''), filters.file_path_pattern):
                    continue

            # Apply file_types filter
            if filters and filters.file_types:
                file_type = Path(chunk.get('file_path', '')).suffix.lstrip('.')
                if file_type not in filters.file_types:
                    continue

            # Apply date range filters
            if filters and filters.date_from:
                chunk_date = datetime.fromisoformat(chunk.get('timestamp', '1970-01-01'))
                if chunk_date < datetime.fromisoformat(filters.date_from):
                    continue

            if filters and filters.date_to:
                chunk_date = datetime.fromisoformat(chunk.get('timestamp', '2099-12-31'))
                if chunk_date > datetime.fromisoformat(filters.date_to):
                    continue

            # Apply token filters
            if filters and filters.min_tokens:
                if chunk.get('tokens', 0) < filters.min_tokens:
                    continue

            if filters and filters.max_tokens:
                if chunk.get('tokens', 99999) > filters.max_tokens:
                    continue

            filtered_chunks.append(chunk)

        # Step 3: Apply relevance boosting (similar to Elasticsearch function_score)
        if validated_query.boost:
            for chunk in filtered_chunks:
                file_path = chunk.get('file_path', '')
                filename = Path(file_path).name

                # Check if this file has a boost factor
                for boost_pattern, boost_factor in validated_query.boost.items():
                    if fnmatch(file_path, boost_pattern) or fnmatch(filename, boost_pattern):
                        # Boost the score
                        chunk['score'] = chunk.get('score', 0) * boost_factor
                        chunk['boosted'] = True
                        chunk['boost_factor'] = boost_factor
                        break

        # Step 4: Re-sort by boosted scores
        filtered_chunks.sort(key=lambda x: x.get('score', 0), reverse=True)

        # Step 5: Apply reranking if requested
        if validated_query.use_reranker and self.use_reranker:
            # Rerank top candidates
            rerank_k = min(validated_query.top_k * 2, len(filtered_chunks))
            top_for_rerank = filtered_chunks[:rerank_k]

            if top_for_rerank:
                reranked = self.reranker.rerank(
                    query_text,
                    top_for_rerank,
                    top_k=validated_query.top_k
                )
                filtered_chunks = reranked + filtered_chunks[rerank_k:]

        # Step 6: Return top_k results
        final_results = filtered_chunks[:validated_query.top_k]

        return {
            'query': query_text,
            'results_count': len(final_results),
            'total_candidates': len(candidates),
            'after_filters': len(filtered_chunks),
            'results': final_results,
            'filters_applied': filters.dict() if filters else None,
            'boost_applied': validated_query.boost
        }

    def query_paginated(
        self,
        query: str,
        search_after: int = None,
        page_size: int = 10,
        **kwargs
    ) -> dict:
        """Execute paginated query with cursor-based navigation (Elasticsearch search_after).

        Avoids deep pagination problems by using a cursor instead of from/size.

        Args:
            query: Search query
            search_after: Cursor position (chunk index to start after)
            page_size: Number of results per page
            **kwargs: Additional query parameters (top_k, use_llm, etc.)

        Returns:
            Dict with paginated results and next cursor

        Example:
            # First page
            page1 = rag.query_paginated("security", page_size=10)
            # Next page
            page2 = rag.query_paginated("security", search_after=page1['next_cursor'], page_size=10)
        """
        # Get large result set (similar to Elasticsearch scroll context)
        total_k = kwargs.get('top_k', 100)

        # Execute direct vector search (avoid LLM call for pagination)
        query_embedding = self.embedder.embed([query])[0]
        candidates = self.vector_store.search(query_embedding, k=total_k)

        # Convert tuples to dicts with scores
        all_chunks = []
        for chunk_dict, score in candidates:
            chunk = dict(chunk_dict)
            chunk['score'] = score
            all_chunks.append(chunk)

        # Calculate pagination
        start = search_after if search_after is not None else 0
        end = start + page_size

        # Get page slice
        page_chunks = all_chunks[start:end]

        # Determine next cursor
        next_cursor = end if end < len(all_chunks) else None

        return {
            'query': query,
            'page_size': len(page_chunks),
            'current_cursor': start,
            'next_cursor': next_cursor,
            'has_next_page': next_cursor is not None,
            'total_available': len(all_chunks),
            'results': page_chunks
        }
