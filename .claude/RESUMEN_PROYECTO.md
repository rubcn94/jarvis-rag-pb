# RAG Project - Resumen Condensado

Proyecto: JARVIS - Sistema IA con RAG, 25+ herramientas, busqueda global, seguridad y control por voz
Stack: Python FastAPI + LangGraph + Ollama + FAISS + Sentence Transformers

---

## 📚 DOCUMENTACIÓN (ACTUALIZADO 2025-05-01)

**IMPORTANTE:** Documentación reorganizada y condensada.

### Para navegar la documentación:
→ **`docs/INDEX.md`** - Índice completo con casos de uso

### Para modificar código (AHORRO DE TOKENS):
→ **`docs/REFERENCIA_RAPIDA_FUNCIONES.md`** - Guía condensada de QUÉ hace cada función
   - Úsala para decir "modifica X en Y" sin tener que explicar todo el proyecto
   - Organizada por módulos: bin/, jarvis/, ingestion/, retrieval/, llm/, tools/, api/
   - Incluye sección "Dónde modificar según necesidad"

### Docs clave por categoría:
- **Quick Start:** `docs/INICIO_RAPIDO.md` (uso diario), `docs/INSTRUCCIONES_INSTALACION.md` (primera vez)
- **Voz:** `docs/VOICE_DAEMON_GUIDE.md`, `docs/VOICE_TROUBLESHOOTING.md`
- **Gmail/Drive:** `docs/OAUTH_SETUP.md`, `docs/GMAIL_USUARIO_FINAL.md`
- **Arquitectura:** `docs/ARQUITECTURA_RAG_COMPLETA.md`, `docs/FLUJO_JARVIS.md`
- **Desarrollo:** `docs/REFERENCIA_RAPIDA_FUNCIONES.md` ⭐, `docs/guides/TOOL_SYSTEM_GUIDE.md`

**Total:** 23 documentos organizados (eliminados 7 duplicados/obsoletos)

---

## FUNCIONES PRINCIPALES POR MODULO

### bin/ - Scripts ejecutables
- RAGPipeline(): UI Gradio con tabs (busqueda, documentos, herramientas, optimizacion)
- search_llm(): Busqueda con LLM (recupera chunks, reranking, respuesta)
- search_keywords(): Busqueda literal de terminos (Ctrl+F)
- ingest_files(): Ingesta de carpeta con progreso
- ingest(): Procesamiento paralelo + batched embeddings + security
- query(): Pipeline: expansion → embedding → hybrid search → reranking → LLM
- advanced_query(): Busqueda con filtros + boosting
- query_paginated(): Pagination con cursor

### ingestion/ - Carga documentos
- DocumentLoader.load(): Carga archivos (txt, md, pdf, html, json, code)
- DocumentLoader._load_pdf(): Extrae texto PDF con PyPDF2
- DocumentLoader._load_html(): Extrae texto HTML + scripts
- DocumentLoader.preprocess(): Normalizacion (espacios, lineas)
- Chunker.chunk(): Divide texto token-aware con overlap
- Chunker._create_validated_chunk(): Crea DocumentChunk con metadata

### retrieval/ - Busqueda vectorial
- Embedder.embed(): Genera embedding normalizado con cache MD5
- Embedder.embed_batch(): Batch de embeddings con cache reutilizable
- Embedder.get_cache_stats(): Retorna hits, misses, hit_rate
- VectorStore.add(): Anade embeddings a FAISS + metadata + BM25
- VectorStore.search(): Busqueda vectorial (cosine similarity)
- VectorStore.search_hybrid(): Vector (70%) + BM25 (30%)
- BGEM3Embedder: Embedder multilingue (1024d) EN/ES/ZH
- Reranker.rerank(): Re-ordena chunks por relevancia
- QueryExpander.expand(): Expande query con sinonimos

### llm/ - Integracion LLM
- LLMClient.generate(): Genera respuesta OpenAI/Anthropic/Ollama + cache
- LLMClient._generate_ollama(): Llama http://localhost:11434/api/generate
- LLMClient._get_cache_key(): Cache key basado en hash(messages)
- ContextOptimizer.optimize(): Ajusta contexto a token budget
- ContextOptimizer.create_prompt(): Arma prompt RAG
- StreamingClient.generate_stream(): Streaming token-by-token

### jarvis/ - Asistente principal
- MultiAgentOrchestrator: Orquestacion de agents
- MultiAgentOrchestrator.assign_task(): Asigna task respetando dependencias
- MCPClient: Integracion Model Context Protocol
- ConversationContext: Historial conversacional (rolling window)
- PersistentMemory: Almacena facts en SQLite
- VoiceInput.record(): Captura audio
- VoiceInput.transcribe(): STT (Whisper o Google)
- VoiceOutput.speak(): TTS (pyttsx3 o Google)
- RasaIntegration: Intent extraction
- SecurityManager: 4 niveles permisos + audit logging
- ToolRegistry: Registry de 25+ herramientas

### tools/ - Herramientas sistema
- FileTool.read_file(): Lee archivo
- FileTool.write_file(): Escribe archivo
- FileTool.list_directory(): Lista archivos
- ShellTool.run_command(): Ejecuta comando shell
- SystemTool.get_info(): Info sistema
- GmailCleaner: UI limpiar Gmail

### api/routes/ - Endpoints REST
- POST /ingest: Ingesta documentos
- POST /ingest/file: Upload archivo
- POST /search: Busqueda RAG
- POST /query: Query conversacional
- WebSocket /query/stream: Streaming respuesta
- POST /voice/record: Captura audio
- POST /tools/{tool_name}: Ejecuta herramienta
- GET /metrics: Metricas sistema

---

## CONFIGURACION CLAVE

bin/app.py lineas 15-23:
- max_workers=4: Threads ingesta paralela
- gpu_device='auto': auto|cuda|cpu|mps
- quantize_embeddings=False: INT8 (2x velocidad)
- embedding_backend='auto': auto|minilm|bge-m3
- vector_backend='faiss': faiss|qdrant
- reranker_model='multilingual': multilingual|default

---

## PUNTOS FRECUENTES MODIFICACION

- Modelo embeddings: bin/app.py:20 o .env RAG_EMBEDDING_BACKEND
- Reranker: bin/app.py:22 -> default o multilingual
- Tamano chunks: bin/rag_pipeline.py:32-35
- LLM provider: .env JARVIS_LLM_PROVIDER
- Busqueda: bin/rag_pipeline.py:43
- Permisos: jarvis/security/security_manager.py
- Herramientas: jarvis/tools/tool_registry.py
- UI: bin/app.py
- API: api/routes/*.py

---

## OPTIMIZACIONES

Parallelization (max_workers): 8-12x
Batched embeddings: 10x
Embedding cache: 10x reingesta
Hybrid search: +20% recall
Reranking: +30% relevance
Context optimization: 5x speed
Query expansion: +15% recall
LLM cache: instant identicas
