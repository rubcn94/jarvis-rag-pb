# Diagrama de Flujo - JARVIS System

## 1. Flujo Principal del Sistema

```mermaid
flowchart TD
    Start([Usuario: Texto/Voz]) --> Input[app_desktop_full.py<br/>Entrada de usuario]
    Input --> Pattern[PatternLearner<br/>Normaliza aliases/typos]
    Pattern --> Intent[Orchestrator._detect_intent<br/>¿Qué quiere hacer?]

    Intent --> Tool{Tipo de Intent}
    Tool -->|tool_execution| Execute[ToolRegistry.execute_tool]
    Tool -->|interactive_tool| Interactive[Presenta opciones]
    Tool -->|search| Search[GlobalSearch]
    Tool -->|question| RAG[RAG Pipeline + LLM]
    Tool -->|directory_path_query| FindDir[FindDirectoryTool]

    Execute --> Result[ToolResult]
    Interactive --> UserChoice[Espera elección del usuario]
    UserChoice --> Execute

    Result --> Memory[ConversationMemory<br/>+ PersistentMemory]
    Memory --> Response[Respuesta al usuario]
    Response --> End([Texto/Voz])
```

## 2. Detección de Intenciones (Intent Detection)

```mermaid
flowchart TD
    Query[Query del usuario] --> Clean[PatternLearner<br/>Limpiar y normalizar]
    Clean --> Priority1{¿Comando de<br/>aprendizaje?}

    Priority1 -->|Sí: "X es Y"| LearnIntent[Intent: pattern_learning]
    Priority1 -->|No| Priority2{¿Git command?}

    Priority2 -->|Sí: commit/push/pull| GitIntent[Intent: git_*]
    Priority2 -->|No| Priority3{¿Clipboard?}

    Priority3 -->|Sí: copiar/pegar| ClipIntent[Intent: clipboard]
    Priority3 -->|No| Priority4{¿Abrir recurso?}

    Priority4 -->|Sí: abre/open| OpenCheck{¿Qué abrir?}
    Priority4 -->|No| Priority5{¿Búsqueda?}

    OpenCheck -->|"abre X en Y"<br/>navegador| WebIntent[Intent: smart_launch]
    OpenCheck -->|Directorio| DirIntent[Intent: open_directory]
    OpenCheck -->|App/Web/File| SmartIntent[Intent: smart_launch]

    Priority5 -->|busca/search| SearchIntent[Intent: search]
    Priority5 -->|No| Default[Intent: question<br/>RAG + LLM]
```

## 3. SmartLauncher - Lógica de Resolución

```mermaid
flowchart TD
    SL_Start[SmartLauncher.execute<br/>query='cysa'] --> SL_Clean[Limpiar query<br/>Remover 'abre', 'el', etc.]
    SL_Clean --> SL_Check{¿Preferencia<br/>guardada?<br/>count >= 2}

    SL_Check -->|Sí| SL_UsePref[Usar preferencia<br/>guardada]
    SL_Check -->|No| SL_Search[Buscar coincidencias]

    SL_Search --> SL_Apps[ApplicationRegistry<br/>Buscar apps nativas]
    SL_Apps --> SL_Dirs[FindDirectoryTool<br/>Buscar directorios]
    SL_Dirs --> SL_Web[WEB_SERVICES<br/>Buscar servicios web]

    SL_Web --> SL_Count{¿Cuántas<br/>coincidencias?}

    SL_Count -->|1| SL_Launch[Lanzar directamente]
    SL_Count -->|>1| SL_Present[Presentar opciones<br/>1, 2, 3...]
    SL_Count -->|0| SL_Error[Error: No encontrado]

    SL_Present --> SL_Wait[Esperar elección<br/>del usuario]
    SL_Wait --> SL_Choice[Usuario elige opción N]
    SL_Choice --> SL_Save[Guardar preferencia<br/>PersistentMemory]
    SL_Save --> SL_Launch

    SL_UsePref --> SL_Launch
    SL_Launch --> SL_End[Abrir recurso]
```

## 4. Sistema de Memoria

```mermaid
flowchart TD
    Mem_Start[Query procesado] --> Mem_Short[ConversationMemory<br/>Buffer corto plazo]
    Mem_Short --> Mem_Context[ContextScope Manager<br/>NAVIGATION/APPLICATION]

    Mem_Context --> Mem_Persist{¿Debe guardarse<br/>permanentemente?}

    Mem_Persist -->|Preferencia de app| Mem_AppPref[PersistentMemory<br/>save_app_preference]
    Mem_Persist -->|Directorio importante| Mem_Dir[PersistentMemory<br/>add_directory]
    Mem_Persist -->|Nota de sesión| Mem_Note[PersistentMemory<br/>append_note]

    Mem_AppPref --> Mem_File[JARVIS.md<br/>Archivo persistente]
    Mem_Dir --> Mem_File
    Mem_Note --> Mem_File

    Mem_File --> Mem_JSON{Sección en<br/>JARVIS.md}

    Mem_JSON -->|Apps| JSON_Apps["🎯 Preferencias de Aplicaciones<br/>{query: {path, type, count}}"]
    Mem_JSON -->|Dirs| JSON_Dirs["📂 Directorios Importantes<br/>- Nombre: path"]
    Mem_JSON -->|Notas| JSON_Notes["📝 Notas de Sesión<br/>### Timestamp"]
```

## 5. Aprendizaje de Preferencias

```mermaid
flowchart TD
    Pref_Start[Usuario busca 'cysa'] --> Pref_Check{¿Primera vez?}

    Pref_Check -->|Sí| Pref_Multiple[Encontrar coincidencias<br/>cysa/, cysa+/, web]
    Pref_Check -->|No<br/>count=1| Pref_Multiple

    Pref_Multiple --> Pref_Present[Mostrar opciones<br/>1. cysa/<br/>2. cysa+/]
    Pref_Present --> Pref_User[Usuario elige opción 2]
    Pref_User --> Pref_Save1[Guardar: count=1<br/>path=cysa+/]

    Pref_Save1 --> Pref_Next[Próxima vez<br/>Usuario busca 'cysa']
    Pref_Next --> Pref_CheckAgain{¿Preferencia<br/>existe?<br/>count >= 2}

    Pref_CheckAgain -->|No<br/>count=1| Pref_ShowAgain[Mostrar opciones]
    Pref_CheckAgain -->|Sí<br/>count >= 2| Pref_Auto[Abrir automáticamente<br/>cysa+/]

    Pref_ShowAgain --> Pref_User2[Usuario elige opción 2]
    Pref_User2 --> Pref_Save2[Guardar: count=2<br/>path=cysa+/]
    Pref_Save2 --> Pref_Learned[✅ Preferencia aprendida]

    Pref_Auto --> Pref_End[Abrir sin preguntar]
```

## 6. Tool Registry - Ejecución de Herramientas

```mermaid
flowchart TD
    TR_Start[ToolRegistry.execute_tool<br/>tool_name, params] --> TR_Security[SecurityManager<br/>Verificar permisos]

    TR_Security -->|Permitido| TR_Get[Obtener tool instance]
    TR_Security -->|Denegado| TR_Error[ToolResult: error]

    TR_Get --> TR_Execute[BaseTool.execute<br/>params]
    TR_Execute --> TR_Result{¿Requiere<br/>confirmación?}

    TR_Result -->|No| TR_Return[ToolResult: success/error]
    TR_Result -->|Sí| TR_Interactive[ToolResult: requires_confirmation<br/>options, proposed_data]

    TR_Interactive --> TR_Wait[Orchestrator presenta opciones<br/>Espera respuesta usuario]
    TR_Wait --> TR_Confirm[handle_user_choice]
    TR_Confirm --> TR_Retry[Re-ejecutar tool<br/>con choice del usuario]
    TR_Retry --> TR_Return
```

## 7. Herramientas Principales

```mermaid
mindmap
  root((JARVIS<br/>Tools))
    File Operations
      ReadFileTool
      ListDirectoryTool
      GetFileInfoTool
      FindDirectoryTool
    Application Control
      OpenApplicationTool
      CloseApplicationTool
      SmartLauncherTool
      OpenClaudeCodeTool
      OpenDirectoryTool
    System Info
      SystemInfoTool
      ProcessListTool
      GetProcessInfoTool
    Search
      SearchFilesTool
      SearchContentTool
      HybridSearchTool
    RAG Pipeline
      IngestDocumentTool
      SearchRAGTool
      ListRAGDocsTool
      DeleteRAGDocTool
      RAGStatsTool
    Git Operations
      GitCommitTool
      GitStatusTool
      GitUpdateTool
    Pattern Learning
      PatternLearningTool
    Clipboard
      ClipboardTool
```

## 8. Componentes del Sistema

```mermaid
graph TB
    subgraph UI["🖥️ Interfaz de Usuario"]
        Desktop[app_desktop_full.py<br/>PyQt5 GUI]
        Voice[VoiceInput/Output<br/>STT/TTS]
    end

    subgraph Core["⚙️ Core System"]
        Orch[JarvisOrchestrator<br/>Coordinador central]
        Config[JarvisConfig<br/>Configuración]
        Security[SecurityManager<br/>Permisos y auditoría]
    end

    subgraph Memory["🧠 Sistema de Memoria"]
        ShortTerm[ConversationMemory<br/>Buffer corto plazo]
        Context[ScopedContextManager<br/>Contexto temporal]
        Persistent[PersistentMemory<br/>JARVIS.md]
    end

    subgraph Tools["🔧 Herramientas"]
        Registry[ToolRegistry<br/>Registro de tools]
        Builtin[22 Built-in Tools]
        Smart[SmartLauncherTool<br/>⭐ Auto-detección]
    end

    subgraph Intelligence["🤖 Inteligencia"]
        Pattern[PatternLearner<br/>Aliases y normalización]
        RAG[RAGPipeline<br/>Embeddings + LLM]
        Intent[IntentDetection<br/>Regex/ML based]
    end

    subgraph Discovery["🔍 Auto-Discovery"]
        AppReg[ApplicationRegistry<br/>Scan apps instaladas]
        PathIdx[PathIndexer<br/>Caché de directorios]
    end

    Desktop --> Orch
    Voice --> Orch
    Orch --> Config
    Orch --> Security
    Orch --> ShortTerm
    Orch --> Persistent
    Orch --> Registry
    Orch --> Pattern
    Orch --> Intent

    Registry --> Builtin
    Builtin --> Smart
    Smart --> AppReg
    Smart --> PathIdx
    Smart --> Persistent

    Intent --> RAG
    Orch --> Context
```

## 9. Flujo de una Query Completa (Ejemplo: "cysa")

```mermaid
sequenceDiagram
    participant U as Usuario
    participant UI as app_desktop_full.py
    participant O as Orchestrator
    participant PL as PatternLearner
    participant ID as IntentDetection
    participant TR as ToolRegistry
    participant SL as SmartLauncher
    participant AR as AppRegistry
    participant FD as FindDirectory
    participant PM as PersistentMemory

    U->>UI: Escribe "cysa"
    UI->>O: process_query("cysa")
    O->>PL: Normalizar query
    PL-->>O: "cysa" (sin cambios)
    O->>ID: Detectar intent
    ID-->>O: {type: tool_execution, tool: smart_launch}
    O->>TR: execute_tool("smart_launch", query="cysa")
    TR->>SL: execute(query="cysa")

    SL->>PM: get_app_preference("cysa")
    PM-->>SL: None (primera vez)

    SL->>AR: find_app("cysa")
    AR-->>SL: [] (no apps)

    SL->>FD: execute(directory_name="cysa")
    FD-->>SL: [C:\Proyectos\Cysa, C:\Cysa+]

    SL-->>TR: ToolResult{type: multiple, matches: [...]}
    TR-->>O: requires_confirmation: true
    O->>UI: Mostrar opciones 1, 2
    UI->>U: ¿Cuál quieres abrir?

    U->>UI: Selecciona opción 2
    UI->>O: handle_user_choice(choice=2)
    O->>TR: execute_tool("smart_launch", choice=2)
    TR->>SL: execute(choice=2)

    SL->>PM: save_app_preference("cysa", "C:\Cysa+", count=1)
    PM-->>SL: Guardado

    SL->>SL: Abrir carpeta C:\Cysa+
    SL-->>TR: ToolResult{success: true}
    TR-->>O: Success
    O->>UI: "✅ Abierto: Carpeta C:\Cysa+"
    UI->>U: Muestra respuesta
```

---

## Resumen de Componentes Clave

### 1. **JarvisOrchestrator** (`orchestrator.py`)
   - Coordinador central del sistema
   - Maneja el flujo completo de queries
   - Integra todos los subsistemas

### 2. **IntentDetection** (`orchestrator._detect_intent_regex`)
   - Analiza queries y determina intención
   - Prioridades: Git > Clipboard > Apps > Search > RAG
   - Soporta comandos naturales

### 3. **SmartLauncherTool** (`smart_launcher_tool.py`)
   - Auto-detección inteligente de recursos
   - Prioridad: Apps > Directorios > Web > Archivos
   - Aprende preferencias del usuario

### 4. **PersistentMemory** (`persistent_memory.py`)
   - Almacena preferencias en JARVIS.md
   - Sistema JSON para apps, directorios, notas
   - Persistente entre sesiones

### 5. **PatternLearner** (`learning.py`)
   - Normaliza aliases ("yt" → "youtube")
   - Corrige typos comunes
   - Aprende nuevos patrones

### 6. **ApplicationRegistry** (`discovery/app_registry.py`)
   - Escanea apps instaladas automáticamente
   - Caché para rendimiento
   - Soporta Windows Store apps

### 7. **PathIndexer** (`discovery/path_indexer.py`)
   - Caché de directorios frecuentes
   - Búsqueda rápida por nombre
   - Auto-actualización

---

## Puntos de Mejora Identificados

### 🎯 Áreas Clave:
1. **Interfaz UI** - Mejorar colores (rojo/azul) y bordes
2. **Rendimiento** - Pre-cargar embedder al inicio
3. **Streaming** - Respuestas LLM en tiempo real
4. **Contexto** - Incluir memoria persistente en prompts LLM
5. **Comandos de voz** - Editar JARVIS.md por voz

### 📊 Métricas Actuales:
- **Herramientas**: 22 built-in tools
- **Tiempo de respuesta**: ~1-2s (con caché)
- **Precisión de intent**: ~95% (heurística)
- **Auto-discovery**: 100% automático
