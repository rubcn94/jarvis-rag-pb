# Arquitectura Completa - RAG System + JARVIS

## 📋 Índice
1. [Visión General del Sistema](#1-visión-general-del-sistema)
2. [Pipeline RAG Completo](#2-pipeline-rag-completo)
3. [Componentes Core](#3-componentes-core)
4. [Flujos de Datos](#4-flujos-de-datos)
5. [Integración JARVIS](#5-integración-jarvis)
6. [Ciclo de Vida de una Query](#6-ciclo-de-vida-de-una-query)

---

## 1. Visión General del Sistema

```mermaid
graph TB
    subgraph UI["🖥️ CAPA DE INTERFAZ"]
        Desktop[app_desktop_full.py<br/>PyQt6 GUI]
        Voice[VoiceInput/VoiceOutput<br/>Whisper + TTS]
    end

    subgraph Orchestration["⚙️ CAPA DE ORQUESTACIÓN"]
        Jarvis[JarvisOrchestrator<br/>Coordinador Central]
        Intent[IntentDetection<br/>NLU + Regex]
        Tools[ToolRegistry<br/>22 Tools]
    end

    subgraph RAG["🧠 CAPA RAG (Retrieval-Augmented Generation)"]
        Ingest[Ingestion Pipeline]
        Vector[VectorStore<br/>FAISS]
        Retrieval[Retrieval Engine]
        LLM[LLM Interface<br/>Ollama/HuggingFace]
    end

    subgraph Storage["💾 CAPA DE ALMACENAMIENTO"]
        Files[.rag_data/<br/>Vectores + Metadata]
        Cache[.rag_cache/<br/>Embeddings Cache]
        Memory[.jarvis/<br/>Persistent Memory]
        Audit[Audit Logs]
    end

    subgraph Discovery["🔍 CAPA DE AUTO-DISCOVERY"]
        AppReg[ApplicationRegistry<br/>Scan System Apps]
        PathIdx[PathIndexer<br/>Directory Cache]
        Pattern[PatternLearner<br/>Alias Learning]
    end

    Desktop --> Jarvis
    Voice --> Jarvis
    Jarvis --> Intent
    Jarvis --> Tools
    Intent --> RAG
    Tools --> RAG
    Tools --> Discovery
    RAG --> Vector
    RAG --> LLM
    Vector --> Files
    Vector --> Cache
    Jarvis --> Memory
    Tools --> Audit
    Discovery --> PathIdx
    Discovery --> AppReg
```

---

## 2. Pipeline RAG Completo

```mermaid
flowchart TD
    Start([Usuario: Query]) --> Mode{Modo de<br/>operación}

    Mode -->|Ingesta| Ingest_Start[Seleccionar documentos]
    Mode -->|Búsqueda| Search_Start[Escribir query]
    Mode -->|Conversación| Conv_Start[Preguntar a LLM]

    %% FLUJO DE INGESTA
    Ingest_Start --> Ingest_Load[Cargar documentos<br/>PDF, TXT, DOCX, MD]
    Ingest_Load --> Ingest_Extract[Extraer texto<br/>PyPDF2/python-docx]
    Ingest_Extract --> Ingest_Chunk[Chunking<br/>RecursiveCharacterTextSplitter]
    Ingest_Chunk --> Ingest_CheckCache{¿Chunk en cache?}

    Ingest_CheckCache -->|Sí| Ingest_LoadCache[Cargar embedding<br/>desde cache]
    Ingest_CheckCache -->|No| Ingest_Embed[Generar embedding<br/>SentenceTransformer]

    Ingest_LoadCache --> Ingest_Store
    Ingest_Embed --> Ingest_SaveCache[Guardar en cache]
    Ingest_SaveCache --> Ingest_Store[Almacenar en FAISS<br/>VectorStore]

    Ingest_Store --> Ingest_Metadata[Guardar metadata<br/>chunks.json]
    Ingest_Metadata --> Ingest_End([Documento indexado])

    %% FLUJO DE BÚSQUEDA
    Search_Start --> Search_Embed[Embedder.embed_query<br/>Generar embedding]
    Search_Embed --> Search_FAISS[FAISS.search<br/>k-NN similarity]
    Search_FAISS --> Search_Retrieve[Recuperar top-k chunks<br/>con scores]
    Search_Retrieve --> Search_Rank[Ranking por relevancia<br/>Cosine similarity]
    Search_Rank --> Search_Return[Devolver resultados<br/>con metadata]
    Search_Return --> Search_End([Resultados al usuario])

    %% FLUJO DE CONVERSACIÓN (LLM)
    Conv_Start --> Conv_Embed[Embedder.embed_query]
    Conv_Embed --> Conv_Retrieve[FAISS.search top-k]
    Conv_Retrieve --> Conv_Context[Construir contexto<br/>Budget de tokens]
    Conv_Context --> Conv_Prompt[Generar prompt<br/>System + Context + Query]
    Conv_Prompt --> Conv_LLM{Proveedor<br/>LLM}

    Conv_LLM -->|Ollama| Conv_Ollama[Ollama API<br/>Local inference]
    Conv_LLM -->|HuggingFace| Conv_HF[HuggingFace API<br/>Cloud inference]

    Conv_Ollama --> Conv_Generate[Generar respuesta<br/>Temperature/Max tokens]
    Conv_HF --> Conv_Generate

    Conv_Generate --> Conv_Return[Devolver respuesta<br/>+ chunks usados]
    Conv_Return --> Conv_Memory[Guardar en<br/>ConversationMemory]
    Conv_Memory --> Conv_End([Respuesta al usuario])
```

---

## 3. Componentes Core

### 3.1 RAGPipeline (`rag_pipeline.py`)

```mermaid
classDiagram
    class RAGPipeline {
        +VectorStore vector_store
        +Embedder embedder
        +LLMInterface llm
        +ChunkingStrategy chunking
        +ingest(file_paths, save=True)
        +query(query, top_k, context_budget, temperature)
        +search(query, top_k)
        +delete_document(filename)
        +list_documents()
        +get_stats()
    }

    class VectorStore {
        +FAISS index
        +List~Chunk~ chunks
        +add_chunks(chunks, embeddings)
        +search(query_embedding, k)
        +delete_chunks_by_file(filename)
        +save()
        +load()
    }

    class Embedder {
        +SentenceTransformer model
        +EmbeddingCache cache
        +embed_texts(texts)
        +embed_query(query)
        +get_embedding_dimension()
    }

    class LLMInterface {
        +str provider
        +generate(prompt, temperature, max_tokens)
        +chat(messages, temperature)
    }

    class ChunkingStrategy {
        +int chunk_size
        +int chunk_overlap
        +split_text(text)
        +split_documents(documents)
    }

    RAGPipeline --> VectorStore
    RAGPipeline --> Embedder
    RAGPipeline --> LLMInterface
    RAGPipeline --> ChunkingStrategy
    VectorStore --> Embedder
```

### 3.2 Almacenamiento de Datos

```mermaid
graph TB
    subgraph Storage[".rag_data/ - Datos Persistentes"]
        FAISS[faiss_index.bin<br/>Índice vectorial FAISS]
        Chunks[chunks.json<br/>Metadata de chunks]
        Config[config.json<br/>Configuración]
    end

    subgraph Cache[".rag_cache/ - Cache de Embeddings"]
        EmbCache[embeddings.json<br/>SHA256 → Embedding]
    end

    subgraph Memory[".jarvis/ - Memoria JARVIS"]
        JarvisMD[JARVIS.md<br/>Preferencias + Contexto]
        Prefs["Preferencias de Apps<br/>{query: {path, count}}"]
    end

    subgraph Audit["audit_log.db - Logs de Seguridad"]
        AuditDB[(SQLite Database<br/>Tool executions)]
    end

    RAGPipeline --> FAISS
    RAGPipeline --> Chunks
    Embedder --> EmbCache
    Orchestrator --> JarvisMD
    Orchestrator --> Prefs
    SecurityManager --> AuditDB
```

---

## 4. Flujos de Datos

### 4.1 Ingesta de Documento

```mermaid
sequenceDiagram
    participant U as Usuario
    participant UI as app_desktop_full
    participant RAG as RAGPipeline
    participant Loader as DocumentLoader
    participant Chunk as ChunkingStrategy
    participant Embed as Embedder
    participant Cache as EmbeddingCache
    participant Vector as VectorStore

    U->>UI: Selecciona archivo PDF
    UI->>RAG: ingest([file.pdf])
    RAG->>Loader: load_document(file.pdf)
    Loader-->>RAG: Document(text, metadata)

    RAG->>Chunk: split_text(text)
    Chunk-->>RAG: List[Chunk]

    loop Para cada chunk
        RAG->>Cache: get_cached(hash(chunk))
        alt Cache hit
            Cache-->>RAG: embedding
        else Cache miss
            RAG->>Embed: embed_texts([chunk])
            Embed-->>RAG: embedding
            RAG->>Cache: save(hash(chunk), embedding)
        end
    end

    RAG->>Vector: add_chunks(chunks, embeddings)
    Vector-->>RAG: Índice actualizado

    RAG->>Vector: save()
    Vector->>Disk: faiss_index.bin + chunks.json
    RAG-->>UI: Ingestion complete
    UI-->>U: "✅ Documento indexado"
```

### 4.2 Query con RAG

```mermaid
sequenceDiagram
    participant U as Usuario
    participant UI as app_desktop_full
    participant RAG as RAGPipeline
    participant Embed as Embedder
    participant Vector as VectorStore
    participant LLM as LLMInterface
    participant Memory as ConversationMemory

    U->>UI: Pregunta: "¿Qué es JARVIS?"
    UI->>RAG: query(query, top_k=3)

    RAG->>Embed: embed_query("¿Qué es JARVIS?")
    Embed-->>RAG: query_embedding

    RAG->>Vector: search(query_embedding, k=3)
    Vector-->>RAG: [(chunk1, score1), (chunk2, score2), (chunk3, score3)]

    RAG->>RAG: build_context(chunks, budget=500 tokens)
    RAG->>LLM: generate(prompt=context+query)

    alt Ollama
        LLM->>Ollama: POST /api/generate
        Ollama-->>LLM: response_text
    else HuggingFace
        LLM->>HF_API: POST /models/...
        HF_API-->>LLM: response_text
    end

    LLM-->>RAG: response + metadata
    RAG->>Memory: add_exchange(query, response)
    RAG-->>UI: QueryResult(response, chunks, metadata)
    UI-->>U: "JARVIS es un asistente IA..."
```

### 4.3 Integración JARVIS → RAG

```mermaid
sequenceDiagram
    participant U as Usuario
    participant Jarvis as JarvisOrchestrator
    participant Intent as IntentDetection
    participant Tools as ToolRegistry
    participant RAG as RAGPipeline

    U->>Jarvis: "Busca en mis documentos sobre Security+"
    Jarvis->>Intent: detect_intent(query)
    Intent-->>Jarvis: {type: tool_execution, tool: search_rag}

    Jarvis->>Tools: execute_tool("search_rag", query="Security+")
    Tools->>RAG: query("Security+", top_k=5)
    RAG-->>Tools: QueryResult(response, chunks)
    Tools-->>Jarvis: ToolResult(success, data)
    Jarvis-->>U: "Encontré 5 referencias a Security+..."
```

---

## 5. Integración JARVIS

### 5.1 Herramientas RAG en JARVIS

```mermaid
mindmap
  root((JARVIS<br/>RAG Tools))
    IngestDocumentTool
      execute file_paths
      Valida permisos
      Llama RAG.ingest
      Retorna ToolResult
    SearchRAGTool
      execute query top_k
      Llama RAG.search
      Formatea resultados
      Retorna ToolResult
    ListRAGDocsTool
      execute
      Lista chunks.json
      Agrupa por archivo
      Retorna lista
    DeleteRAGDocTool
      execute filename
      Llama RAG.delete_document
      Actualiza índice
      Retorna confirmación
    RAGStatsTool
      execute
      Total documentos
      Total chunks
      Uso de disco
      Retorna estadísticas
```

### 5.2 Flujo Completo: Usuario → JARVIS → RAG → LLM

```mermaid
flowchart TD
    User[Usuario] -->|Texto/Voz| UI[app_desktop_full.py]
    UI --> Jarvis[JarvisOrchestrator]

    Jarvis --> Pattern[PatternLearner<br/>Normalizar]
    Pattern --> Intent[IntentDetection]

    Intent --> Decision{¿Qué tipo<br/>de query?}

    Decision -->|"Busca en docs"| Tool_Search[SearchRAGTool]
    Decision -->|"Ingiere archivo"| Tool_Ingest[IngestDocumentTool]
    Decision -->|Pregunta general| Tool_Question[QuestionTool]
    Decision -->|Otro comando| Other[Otras Tools]

    Tool_Search --> RAG[RAGPipeline]
    Tool_Ingest --> RAG
    Tool_Question --> RAG

    RAG --> Embedder[SentenceTransformer<br/>all-MiniLM-L6-v2]
    RAG --> VectorStore[FAISS Index]
    RAG --> LLM_Provider{Proveedor<br/>LLM}

    LLM_Provider -->|Local| Ollama[Ollama<br/>llama3.2:3b]
    LLM_Provider -->|Cloud| HF[HuggingFace API]

    Ollama --> Response[Generar respuesta]
    HF --> Response

    Response --> Memory[ConversationMemory]
    Memory --> UI
    UI --> User
```

---

## 6. Ciclo de Vida de una Query

### Query Ejemplo: "Explícame qué es JARVIS según mis documentos"

```mermaid
stateDiagram-v2
    [*] --> Recepción: Usuario escribe/habla

    Recepción --> Normalización: PatternLearner
    Normalización --> DetecciónIntent: IntentDetection
    DetecciónIntent --> DecisiónTool: ¿Es pregunta RAG?

    state DecisiónTool <<choice>>
    DecisiónTool --> ToolRAG: Sí (contiene "documentos", "busca")
    DecisiónTool --> ToolOtro: No

    ToolRAG --> EmbedQuery: SearchRAGTool
    EmbedQuery --> BusquedaVectorial: Embedder.embed_query
    BusquedaVectorial --> Recuperación: FAISS.search(top_k=3)
    Recuperación --> ConstrucciónContexto: Budget 500 tokens

    ConstrucciónContexto --> GeneraciónLLM: Prompt + Context
    GeneraciónLLM --> InferenciaModelo: Ollama llama3.2

    state InferenciaModelo {
        [*] --> Tokenización
        Tokenización --> Inferencia
        Inferencia --> Detokenización
        Detokenización --> [*]
    }

    InferenciaModelo --> PostProcesamiento: Respuesta generada
    PostProcesamiento --> GuardarMemoria: ConversationMemory
    GuardarMemoria --> MostrarUsuario: UI

    MostrarUsuario --> [*]: Ciclo completo

    ToolOtro --> EjecutarOtraHerramienta
    EjecutarOtraHerramienta --> MostrarUsuario
```

---

## 7. Optimizaciones Implementadas

### 7.1 Caché de Embeddings

```mermaid
graph LR
    A[Chunk de texto] --> B{¿Hash en cache?}
    B -->|Sí| C[Cargar embedding]
    B -->|No| D[Generar con modelo]
    D --> E[Guardar en cache]
    E --> F[Retornar embedding]
    C --> F

    style C fill:#10b981
    style D fill:#f59e0b
    style E fill:#3b82f6
```

**Beneficio:** Reduce tiempo de ingesta en ~60% en documentos repetidos

### 7.2 Indexación FAISS

```
FAISS Index Type: IndexFlatL2
- Búsqueda exacta (no aproximada)
- Complejidad: O(n) pero muy rápido para n < 100k
- Trade-off: Precisión 100% vs. velocidad moderada
```

### 7.3 Chunking Estratégico

```python
RecursiveCharacterTextSplitter(
    chunk_size=700,          # Balanceo: contexto vs. granularidad
    chunk_overlap=70,        # 10% overlap para continuidad semántica
    separators=["\n\n", "\n", ". ", " "]  # Prioriza separadores naturales
)
```

---

## 8. Estructura de Datos

### 8.1 Chunk Object

```json
{
  "content": "JARVIS es un asistente de IA que...",
  "metadata": {
    "filename": "README.md",
    "filepath": "/path/to/your/project/Proyectos/RAG/README.md",
    "chunk_index": 0,
    "total_chunks": 15,
    "start_char": 0,
    "end_char": 700
  },
  "embedding": [0.123, -0.456, 0.789, ...],  // 384 dimensiones
  "hash": "a3f2e1..."  // SHA256 del content
}
```

### 8.2 QueryResult Object

```json
{
  "response": "JARVIS es un sistema de orquestación...",
  "chunks_used": [
    {
      "content": "...",
      "filename": "README.md",
      "score": 0.89
    }
  ],
  "metadata": {
    "query": "¿Qué es JARVIS?",
    "top_k": 3,
    "model": "llama3.2:3b",
    "temperature": 0.7,
    "tokens_used": 234,
    "duration_ms": 1543
  }
}
```

---

## 9. Métricas del Sistema

| Métrica | Valor Típico | Objetivo |
|---------|-------------|----------|
| **Ingesta** | 2-5 docs/sec | Parallelizar |
| **Búsqueda** | < 200ms | < 100ms |
| **Generación LLM** | 1-3 seg | Streaming |
| **Cache Hit Rate** | 60-80% | > 80% |
| **Precisión Retrieval** | ~85% | > 90% |
| **Tokens/Query** | 200-500 | Optimizar |

---

## 10. Puntos de Mejora Identificados

### 🎯 Alto Impacto
1. **Streaming de respuestas LLM** - Mejor UX
2. **Reranking de chunks** - Mayor precisión
3. **Hybrid Search** (dense + sparse) - Mejor recall
4. **Metadata filtering** - Búsquedas específicas

### 📊 Medio Impacto
5. **Pre-cargar embedder al inicio** - Reducir latencia
6. **Batch ingestion** - Más eficiente
7. **Compresión de índice FAISS** - Menos disco

### 🔮 Largo Plazo
8. **Fine-tuning del embedder** - Dominio específico
9. **Multi-modal RAG** - Imágenes + texto
10. **Distributed FAISS** - Escalar a millones de docs

---

## 11. Diagrama de Arquitectura Final

```mermaid
graph TB
    subgraph Frontend["🎨 FRONTEND"]
        UI_Desktop[PyQt6 Desktop App]
        UI_Voice[Voice Interface]
    end

    subgraph Backend["⚙️ BACKEND"]
        Orchestrator[JARVIS Orchestrator]
        Tools[Tool Registry 22 tools]
        RAG_Core[RAG Pipeline]
    end

    subgraph ML["🧠 ML MODELS"]
        Embedder[SentenceTransformer<br/>all-MiniLM-L6-v2<br/>384 dimensions]
        LLM[Ollama llama3.2:3b<br/>3.2B parameters]
    end

    subgraph Data["💾 DATA LAYER"]
        FAISS[(FAISS Index<br/>L2 distance)]
        JSON[(chunks.json<br/>Metadata)]
        Cache[(Embeddings Cache<br/>60-80% hit rate)]
        Memory[(JARVIS.md<br/>Persistent Memory)]
    end

    Frontend --> Orchestrator
    Orchestrator --> Tools
    Tools --> RAG_Core
    RAG_Core --> Embedder
    RAG_Core --> LLM
    RAG_Core --> FAISS
    RAG_Core --> JSON
    Embedder --> Cache
    Orchestrator --> Memory

    style Frontend fill:#3b82f6
    style Backend fill:#10b981
    style ML fill:#8b5cf6
    style Data fill:#f59e0b
```

---

## Resumen Ejecutivo

### Flujo Simplificado

1. **Usuario** → Pregunta/Comando
2. **JARVIS** → Detecta intención
3. **RAG Pipeline** → Si es búsqueda de conocimiento:
   - Embedder → Convierte query a vector
   - FAISS → Busca chunks similares
   - LLM → Genera respuesta con contexto
4. **Usuario** ← Respuesta enriquecida

### Componentes Críticos

- **RAGPipeline**: Orquesta ingesta, búsqueda y generación
- **VectorStore**: FAISS + metadata JSON
- **Embedder**: Convierte texto → vectores (384D)
- **LLM**: Genera respuestas naturales con contexto
- **JarvisOrchestrator**: Coordina todo el sistema

---

**Última actualización:** 2026-04-26
**Autor:** System Architecture Diagram
