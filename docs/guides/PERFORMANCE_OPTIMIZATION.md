# Guía de Optimización de Rendimiento - JARVIS

## Problemas Identificados

### 1. **Carga Lenta del Modelo de Embeddings** ⏳
**Síntoma:** La primera consulta tarda ~15 segundos

**Causa:**
```python
# En rag_pipeline.py línea 89-91
@property
def embedder(self):
    if self._embedder is None:
        self._embedder = Embedder(self.embedding_model)  # ⚠️ Carga completa del modelo
```

**Solución:**
- Pre-cargar el modelo al iniciar la app (no lazy loading)
- Usar modelo más pequeño si es necesario
- Cachear embeddings de consultas frecuentes

---

### 2. **Llamadas Síncronas al LLM** 🔄
**Síntoma:** La UI se congela mientras espera respuesta del LLM

**Causa:**
```python
# En app_desktop_full.py línea 756
response = self.jarvis.process_query(query)  # ⚠️ Llamada bloqueante
```

**Solución:** Usar `QThread` worker (ya existe `SearchWorker`, extender para queries)

---

### 3. **Inicialización Pesada de Componentes** 🏗️
**Síntoma:** JARVIS tarda en inicializarse

**Causa:**
- Se crean múltiples `GlobalSearch` instances (4x en logs)
- Se inicializa `SecurityManager` con base de datos
- Se registran 16 herramientas con validación

**Solución:** Singleton pattern para componentes compartidos

---

## Optimizaciones Implementables

### PRIORIDAD ALTA 🔴

#### 1. **Pre-cargar Embedder al Inicio**

**Modificar:** `app_desktop_full.py`

```python
class RAGDesktopApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.pipeline = RAGPipeline()

        # ✅ NUEVO: Pre-cargar embedder al inicio
        self.init_progress = QProgressDialog("Cargando modelo de embeddings...", None, 0, 0, self)
        self.init_progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.init_progress.show()

        # Forzar carga del embedder
        _ = self.pipeline.embedder  # Trigger lazy loading

        self.init_progress.close()

        # Initialize JARVIS
        self.jarvis = JarvisOrchestrator(JarvisConfig())
        self.init_ui()
```

**Efecto:** El usuario ve un diálogo "Cargando..." en vez de UI congelada.

---

#### 2. **Usar Worker Thread para Queries JARVIS**

**Crear:** `JarvisQueryWorker` en `app_desktop_full.py`

```python
class JarvisQueryWorker(QThread):
    """Worker thread for JARVIS queries (non-blocking)."""
    finished = pyqtSignal(object)
    progress = pyqtSignal(str)

    def __init__(self, jarvis, query):
        super().__init__()
        self.jarvis = jarvis
        self.query = query

    def run(self):
        """Execute query in background."""
        try:
            self.progress.emit("🤖 Procesando...")
            response = self.jarvis.process_query(self.query)
            self.finished.emit({"type": "success", "data": response})
        except Exception as e:
            self.finished.emit({"type": "error", "data": str(e)})
```

**Modificar:** `send_jarvis_message()`

```python
def send_jarvis_message(self):
    query = self.jarvis_input.text().strip()
    if not query:
        return

    self.jarvis_input.clear()
    self.jarvis_chat_display.append(f"\n🧑 Usuario: {query}")
    self.jarvis_chat_display.append("⏳ Procesando...")

    # ✅ NUEVO: Usar worker thread
    self.jarvis_worker = JarvisQueryWorker(self.jarvis, query)
    self.jarvis_worker.progress.connect(self.on_jarvis_progress)
    self.jarvis_worker.finished.connect(self.on_jarvis_finished)
    self.jarvis_worker.start()

def on_jarvis_progress(self, message):
    """Update progress."""
    # Actualizar UI con progreso

def on_jarvis_finished(self, result):
    """Handle completion."""
    if result['type'] == 'success':
        response = result['data']
        answer = response.get('answer', 'Sin respuesta')
        self.jarvis_chat_display.append(f"🤖 JARVIS: {answer}\n")
        # ... resto del código
```

**Efecto:** La UI no se congela durante consultas LLM.

---

### PRIORIDAD MEDIA 🟡

#### 3. **Cachear Embeddings de Consultas Frecuentes**

**Modificar:** `retrieval/embedder.py`

```python
class Embedder:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_embedding_dimension()
        self._cache = {}  # ✅ NUEVO: Cache de embeddings

    def embed(self, text: str) -> np.ndarray:
        # ✅ NUEVO: Check cache
        if text in self._cache:
            return self._cache[text]

        embedding = self.model.encode(text, convert_to_numpy=True)
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm

        # ✅ NUEVO: Store in cache (limit to 100 entries)
        if len(self._cache) < 100:
            self._cache[text] = embedding

        return embedding
```

**Efecto:** Consultas repetidas (ej. "hola", "ayuda") son instantáneas.

---

#### 4. **Reducir Logging en Producción**

**Modificar:** `jarvis/config.py`

```python
class JarvisConfig:
    def __init__(self):
        # ...
        self.log_level = "WARNING"  # Cambiar de INFO a WARNING
```

**Efecto:** Menos I/O de disco, respuestas más rápidas.

---

### PRIORIDAD BAJA 🟢

#### 5. **Usar Modelo de Embeddings Más Pequeño**

**Alternativas al actual `all-MiniLM-L6-v2`:**

| Modelo | Dimensiones | Tamaño | Velocidad | Calidad |
|--------|-------------|--------|-----------|---------|
| all-MiniLM-L6-v2 (actual) | 384 | 80MB | Media | Buena |
| **paraphrase-MiniLM-L3-v2** | 384 | 60MB | ⚡ **Rápido** | Aceptable |
| all-MiniLM-L12-v2 | 384 | 120MB | Lenta | Mejor |

**Modificar:** `jarvis/config.py`

```python
self.embedding_model = "paraphrase-MiniLM-L3-v2"  # Más rápido
```

---

#### 6. **Lazy Loading Optimizado de Componentes**

**Problema actual:** Se crean 4 instancias de `GlobalSearch`

**Solución:** Singleton pattern

```python
# En jarvis/search/global_search.py
_instance = None

class GlobalSearch:
    def __new__(cls, *args, **kwargs):
        global _instance
        if _instance is None:
            _instance = super().__new__(cls)
        return _instance
```

---

## Plan de Implementación Sugerido

### Fase 1: Arreglos Urgentes (HOY) ⚡
- [x] Configurar español en prompts
- [ ] Añadir `JarvisQueryWorker` (no bloquear UI)
- [ ] Pre-cargar embedder con progress dialog

### Fase 2: Mejoras de UX (ESTA SEMANA) 📈
- [ ] Implementar caché de embeddings
- [ ] Reducir logging a WARNING
- [ ] Añadir indicador de "escribiendo..." mientras LLM responde

### Fase 3: Optimizaciones Avanzadas (FUTURO) 🚀
- [ ] Singleton pattern para componentes
- [ ] Evaluar modelo embedding más rápido
- [ ] Streaming de respuestas LLM (mostrar palabra por palabra)

---

## Métricas Esperadas

### Antes
```
- Primera consulta: ~15s (carga modelo)
- Consultas posteriores: ~3-5s (LLM)
- UI congelada: ✅ SÍ
```

### Después (Fase 1)
```
- Inicio app: ~15s (pre-carga con diálogo)
- Primera consulta: ~3-5s (solo LLM)
- Consultas posteriores: ~3-5s
- UI congelada: ❌ NO
```

### Después (Fase 2)
```
- Inicio app: ~15s
- Primera consulta: ~2-3s (caché + menos logs)
- Consultas repetidas: <1s (caché)
- UI congelada: ❌ NO
```

---

## Código Listo para Implementar

He preparado las modificaciones más críticas. ¿Quieres que implemente:

1. **JarvisQueryWorker** (arregla UI congelada) - 5 min
2. **Pre-carga de embedder** (mejor UX inicial) - 3 min
3. **Caché de embeddings** (consultas más rápidas) - 2 min

O prefieres que haga las 3 de una vez?
