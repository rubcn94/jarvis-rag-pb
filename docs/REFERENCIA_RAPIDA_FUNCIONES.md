# REFERENCIA RÁPIDA - Funciones del Proyecto RAG

**Propósito:** Guía condensada para dirigir modificaciones sin explicar todo el proyecto cada vez.

---

## 📁 Estructura Principal

```
RAG/
├── bin/               # Scripts ejecutables (UI, pipeline)
├── jarvis/            # Asistente conversacional + tools + MCP
├── ingestion/         # Carga y procesamiento de documentos
├── retrieval/         # Búsqueda vectorial (FAISS/Qdrant) + embeddings
├── llm/               # Cliente LLM (Ollama/OpenAI/Anthropic)
├── tools/             # Herramientas del sistema (archivos, shell)
├── api/               # Endpoints REST (FastAPI)
└── docs/              # Documentación
```

---

## 🔧 Funciones Principales por Módulo

### **bin/** - Scripts Ejecutables

#### `bin/app.py`
- `get_stats_card()` → Muestra stats de DB (chunks/tokens)
- `search_keywords(question)` → Búsqueda literal tipo Ctrl+F
- `search_llm(question, ...)` → Búsqueda con LLM + contexto RAG
- `ingest_files(folder_path)` → Ingerir carpeta completa con progreso
- `list_files()` → Listar archivos indexados
- `clear_db()` → Limpiar base de datos vectorial
- `get_optimization_stats()` → Stats de GPU, cache, workers
- `search_by_filename(query)` → Buscar chunks por nombre de archivo

#### `bin/rag_pipeline.py`
- `RAGPipeline.__init__(...)` → Inicializar pipeline (embedder, vector store, LLM, security)
- `ingest(file_paths, save=True)` → Ingerir docs con paralelización + validación seguridad
- `query(question, top_k, ...)` → Query con búsqueda híbrida + reranking + expansión
- `list_indexed_documents()` → Listar todos los docs con metadata
- `delete_document(file_path)` → Eliminar doc del índice
- `advanced_query(query_dict)` → Query con filtros + boosting (estilo Elasticsearch)
- `query_paginated(query, search_after, ...)` → Paginación cursor-based

---

### **jarvis/** - Asistente Conversacional

#### `jarvis/conversation_context.py`
- `ConversationContextManager.update_entity(name, type, metadata)` → Trackear entidad mencionada
- `get_entity(name)` → Obtener entidad (si no está stale)
- `get_recent_entity()` → Última entidad mencionada
- `is_followup_query(query)` → Detectar si es pregunta de seguimiento
- `get_followup_entity(query)` → Obtener entidad sobre la que pregunta

#### `jarvis/tools/tool_registry.py`
- `ToolRegistry.register_tool(tool)` → Registrar herramienta
- `execute_tool(name, **kwargs)` → Ejecutar tool con validación seguridad
- `list_tools(category)` → Listar tools disponibles
- `get_tool_info(name)` → Info de herramienta (params, permisos)
- `search_tools(query)` → Buscar tools por nombre/descripción

#### `jarvis/mcp_client.py`
- `MCPClientManager.from_config(config_path)` → Cargar servers MCP desde YAML
- `list_all_tools()` → Listar todas las tools de todos los servers MCP
- `call_tool(tool_name, params)` → Ejecutar tool MCP

---

### **ingestion/** - Carga de Documentos

#### `ingestion/document_loader.py`
- `DocumentLoader.load(file_path)` → Cargar doc (TXT, PDF, HTML, JSON, código)
- `_load_txt(path)` → Cargar texto plano
- `_load_pdf(path)` → Extraer texto de PDF (PyPDF2)
- `_load_html(path)` → Extraer texto de HTML (BeautifulSoup)
- `_load_json(path)` → Cargar JSON
- `load_from_text(text, metadata)` → Cargar desde string directo

#### `ingestion/chunker.py`
- `Chunker.chunk(text, metadata)` → Dividir texto en chunks con overlap
- `_estimate_tokens(text)` → Estimar tokens (heurística rápida)

---

### **retrieval/** - Búsqueda Vectorial

#### `retrieval/vector_store.py` (FAISS)
- `VectorStore.add(embeddings, chunks)` → Añadir embeddings + metadata
- `search(query_embedding, k, threshold)` → Búsqueda vectorial pura
- `search_hybrid(query_embedding, query_text, k, alpha)` → Híbrido (vector 70% + BM25 30%)
- `_rebuild_bm25()` → Reconstruir índice BM25 para keyword search
- `save()` / `load()` → Persistir/cargar índice

#### `retrieval/embedder.py`
- `Embedder.embed(texts)` → Generar embeddings con cache
- `embed_batch(texts)` → Batch embedding optimizado
- `get_cache_stats()` → Stats del cache de embeddings

#### `retrieval/reranker.py`
- `Reranker.rerank(query, chunks, top_k)` → Re-rankear chunks con modelo cross-encoder

#### `retrieval/query_expander.py`
- `QueryExpander.expand(query)` → Expandir query con sinónimos/términos relacionados

---

### **llm/** - Cliente LLM

#### `llm/llm_client.py`
- `LLMClient.generate(messages, temperature, max_tokens, use_cache)` → Generar respuesta
- `_generate_ollama(messages, ...)` → Generación con Ollama (local)
- `_generate_openai(messages, ...)` → Generación con OpenAI
- `_generate_anthropic(messages, ...)` → Generación con Anthropic
- `_get_cache_key(messages, ...)` → Generar key para cache de respuestas
- `_get_from_cache(cache_key)` / `_save_to_cache(...)` → Cache de respuestas

#### `llm/context_optimizer.py`
- `ContextOptimizer.optimize(chunks, budget)` → Optimizar contexto para fit en budget de tokens
- `create_prompt(context, question)` → Crear prompt RAG con contexto

---

### **tools/** - Herramientas del Sistema

#### `tools/file_tool.py`
- Operaciones de archivos (leer, escribir, crear directorio, eliminar)

#### `tools/shell_tool.py`
- Ejecución de comandos shell con validación seguridad

#### `tools/system_tool.py`
- Operaciones de sistema (info CPU, memoria, abrir apps, abrir URLs)

---

### **api/** - Endpoints REST

#### `api/main.py`
- `POST /query` → Query RAG
- `POST /ingest` → Ingerir documentos
- `GET /stats` → Estadísticas
- `GET /health` → Health check
- `GET /documents` → Listar docs indexados
- `DELETE /documents/{file_path}` → Eliminar doc
- `POST /advanced_query` → Query avanzado con filtros

---

## 🎯 Dónde Modificar Según Necesidad

### Cambiar modelo de embeddings
→ `RAGPipeline.__init__()` en `bin/rag_pipeline.py` (parámetro `embedding_model`)

### Cambiar LLM provider/model
→ `RAGPipeline.__init__()` en `bin/rag_pipeline.py` (parámetros `llm_provider`, `llm_model`)

### Modificar UI Gradio
→ `bin/app.py` (sección de interfaz desde línea ~477)

### Ajustar chunk size/overlap
→ `RAGPipeline.__init__()` en `bin/rag_pipeline.py` (parámetros `chunk_size`, `chunk_overlap`)

### Añadir nuevo formato de archivo
→ `ingestion/document_loader.py` → Añadir método `_load_EXTENSION()` y case en `load()`

### Modificar búsqueda híbrida (ratio vector/BM25)
→ `retrieval/vector_store.py` → `search_hybrid()` (parámetro `alpha`)

### Añadir nueva tool al registry
→ Crear tool en `tools/` → Registrar en orchestrator/main con `ToolRegistry.register_tool()`

### Cambiar validación de seguridad
→ `jarvis/security/manager.py` → Modificar reglas en `is_allowed()`, `ALLOWED_PATHS`, etc.

### Modificar contexto conversacional (seguimiento de entidades)
→ `jarvis/conversation_context.py` → Ajustar `decay_minutes`, `followup_indicators`

---

## 💡 Notas Importantes

1. **Cache Python:** Siempre limpiar `__pycache__` después de cambios:
   ```bash
   taskkill /F /IM python.exe /T 2>nul
   find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
   ```

2. **Lazy Loading:** `RAGPipeline` usa lazy loading para embedder, LLM, vector_store → Se inicializan en primer uso

3. **Seguridad:** Todas las operaciones de archivo/shell pasan por `SecurityManager` (permisos, audit log)

4. **Paralelización:** Ingesta usa `ThreadPoolExecutor` con `max_workers` (default 4)

5. **Backends intercambiables:**
   - Vector store: FAISS (default) ↔ Qdrant
   - Embeddings: MiniLM ↔ BGE-M3
   - LLM: Ollama ↔ OpenAI ↔ Anthropic

---

**Última actualización:** 2025-05-01
