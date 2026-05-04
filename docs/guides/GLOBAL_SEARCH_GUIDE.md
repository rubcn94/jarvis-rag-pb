# Global Search System - Guía Completa

## Resumen

El sistema de búsqueda global de JARVIS integra dos motores de búsqueda complementarios con seguridad granular:

✅ **Búsqueda por Metadata** - Everything CLI / Python Glob fallback
✅ **Búsqueda por Contenido** - Ripgrep / Python Regex fallback
✅ **API Unificada** - GlobalSearch con 3 modos (METADATA, CONTENT, HYBRID)
✅ **Seguridad Integrada** - Filtrado automático según SecurityManager
✅ **Fallbacks Automáticos** - Funciona sin herramientas externas

## Arquitectura

```
jarvis/search/
├── __init__.py             # Exports module API
├── metadata_search.py      # Filename/metadata search
├── content_search.py       # File content search
└── global_search.py        # Unified API with security
```

### Componentes

#### 1. MetadataSearch
Busca archivos por metadata (nombre, extensión, tamaño, fecha).

**Motor Principal:** Everything CLI (`es.exe`)
**Fallback:** Python glob + stat

**Características:**
- Búsqueda ultra-rápida de nombres de archivo (Everything)
- Filtrado por extensión
- Ordenamiento (nombre, tamaño, fecha)
- Búsqueda de archivos recientes (últimos N días)

#### 2. ContentSearch
Busca dentro del contenido de archivos.

**Motor Principal:** Ripgrep (`rg.exe`)
**Fallback:** Python regex line-by-line

**Características:**
- Búsqueda con expresiones regulares
- Case-sensitive / case-insensitive
- Whole word matching
- Líneas de contexto (N antes/después del match)
- Filtrado por extensión

#### 3. GlobalSearch
API unificada con 3 modos de búsqueda.

**Modos:**
- **METADATA**: Solo búsqueda por nombre/metadata
- **CONTENT**: Solo búsqueda en contenido
- **HYBRID**: Combina ambos métodos

**Integración de Seguridad:**
- Valida cada resultado con `SecurityManager.is_allowed()`
- Respeta `allow_list.yaml` y `deny_list.yaml`
- Filtra archivos bloqueados automáticamente
- Audit logging de todas las búsquedas

## Instalación de Herramientas Externas

### Opción 1: Usar Fallbacks Python (Ya funciona)

El sistema ya funciona sin instalar nada adicional, usando:
- Python glob para metadata search
- Python regex para content search

**Rendimiento:** Aceptable para proyectos pequeños/medianos

### Opción 2: Instalar Everything CLI (Recomendado para Windows)

**Velocidad:** 100x más rápido que glob para metadata search

```bash
# 1. Descargar Everything CLI
# https://www.voidtools.com/downloads/

# 2. Añadir es.exe al PATH:
# - Instalar Everything (incluye es.exe)
# - O descargar es.exe standalone y añadirlo a C:\Windows\System32\

# 3. Verificar instalación
es.exe --version
```

### Opción 3: Instalar Ripgrep (Recomendado para todos)

**Velocidad:** 10-50x más rápido que Python regex

```bash
# Windows (Chocolatey)
choco install ripgrep

# Windows (Scoop)
scoop install ripgrep

# Windows (GitHub Release)
# Descargar de: https://github.com/BurntSushi/ripgrep/releases
# Extraer rg.exe a C:\Windows\System32\

# Verificar instalación
rg --version
```

**Nota:** Ripgrep es multiplataforma (Windows, Linux, macOS)

## Uso Básico

### Ejemplo 1: Búsqueda Simple por Metadata

```python
from jarvis.search import GlobalSearch, SearchMode
from jarvis.security import PermissionLevel

# Crear instancia de búsqueda
search = GlobalSearch(permission_level=PermissionLevel.NORMAL)

# Buscar archivos por nombre
results = search.search(
    query='README',
    mode=SearchMode.METADATA,
    path='/path/to/your/project/Proyectos',
    max_results=10
)

# Mostrar resultados
for result in results:
    print(f"{result['name']}")
    print(f"  Path: {result['path']}")
    print(f"  Size: {result['size']:,} bytes")
    print()
```

**Salida:**
```
README.md
  Path: /path/to/your/project/Proyectos/RAG/README.md
  Size: 5,432 bytes

README.md
  Path: /path/to/your/project/Proyectos/Sec+/README.md
  Size: 12,345 bytes
```

### Ejemplo 2: Búsqueda de Contenido

```python
from jarvis.search import GlobalSearch, SearchMode

search = GlobalSearch()

# Buscar dentro de archivos Python
results = search.search(
    query='SecurityManager',
    mode=SearchMode.CONTENT,
    path='/path/to/your/project/Proyectos/RAG',
    extensions=['.py'],
    include_context=True,
    max_results=5
)

# Mostrar con contexto
for result in results:
    print(f"{result['file']}:{result['line_number']}")

    # Context before
    if 'context_before' in result:
        for line in result['context_before']:
            print(f"  {line}")

    # Matching line
    print(f"> {result['line']}")

    # Context after
    if 'context_after' in result:
        for line in result['context_after']:
            print(f"  {line}")
    print()
```

**Salida:**
```
/path/to/your/project/Proyectos/RAG/rag_pipeline.py:3
  import logging
  from pathlib import Path
> from jarvis.security import SecurityManager, PermissionLevel

  logger = logging.getLogger(__name__)

/path/to/your/project/Proyectos/RAG/rag_pipeline.py:42

  # Initialize security
> self.security = SecurityManager(
      permission_level=permission_level,
      use_persistent_audit=False
```

### Ejemplo 3: Búsqueda Híbrida

```python
from jarvis.search import GlobalSearch, SearchMode

search = GlobalSearch()

# Buscar tanto en nombres como contenido
results = search.search(
    query='config',
    mode=SearchMode.HYBRID,
    path='/path/to/your/project/Proyectos/RAG',
    max_results=10
)

# Resultados combinados
for result in results:
    if result['type'] == 'metadata':
        print(f"[FILE] {result['name']} ({result['size']} bytes)")
    else:
        print(f"[CONTENT] {result['file']}:{result['line_number']}")
        print(f"  {result['line'][:80]}...")
```

**Salida:**
```
[FILE] config.yaml (234 bytes)
[CONTENT] jarvis/config.py:15
  CONFIG_DIR = Path.home() / ".jarvis" / "config"
[FILE] jarvis/config.py (1,234 bytes)
[CONTENT] rag_pipeline.py:87
  # Load configuration from config.yaml
```

## Funciones Especializadas

### Buscar Archivos Recientes

```python
from jarvis.search import GlobalSearch

search = GlobalSearch()

# Archivos modificados en los últimos 7 días
results = search.search_recent_files(
    days=7,
    path='/path/to/your/project/Proyectos/RAG',
    extensions=['.py', '.md'],
    max_results=20
)

for result in results:
    from datetime import datetime
    mod_time = datetime.fromtimestamp(result['modified'])
    print(f"{result['name']} - {mod_time.strftime('%Y-%m-%d %H:%M')}")
```

### Buscar por Extensión

```python
from jarvis.search import GlobalSearch

search = GlobalSearch()

# Todos los archivos Python
results = search.search_by_extension(
    extension='.py',
    path='/path/to/your/project/Proyectos/RAG',
    max_results=50
)

print(f"Found {len(results)} Python files:")
for result in results:
    print(f"  {result['path']}")
```

### Buscar en Archivo Específico

```python
from jarvis.search import GlobalSearch

search = GlobalSearch()

# Buscar patrón en un solo archivo
allowed, results = search.search_in_file(
    file_path='/path/to/your/project/Proyectos/RAG/rag_pipeline.py',
    pattern='def.*ingest',
    case_sensitive=False,
    context_lines=2
)

if allowed:
    print(f"Found {len(results)} matches")
    for result in results:
        print(f"  Line {result['line_number']}: {result['line']}")
else:
    print("Access denied by security")
```

## Integración con Seguridad

GlobalSearch valida **automáticamente** cada resultado con SecurityManager.

### Archivos Permitidos

Solo archivos en rutas de `allow_list.yaml`:

```yaml
indexed_paths:
  projects:
    - path: "/path/to/your/project/Proyectos"
      recursive: true
      priority: "HIGH"

  documents:
    - path: "/path/to/your/project/Documents"
      recursive: true
      priority: "MEDIUM"
```

### Archivos Bloqueados

Archivos que matchean `deny_list.yaml` son automáticamente filtrados:

```yaml
patterns:
  credentials:
    - "**/.env"
    - "**/.ssh/**"
    - "**/*password*"
    - "**/*.pem"

  system_cache:
    - "**/AppData/Local/Temp/**"
    - "**/__pycache__/**"
```

### Ejemplo: Búsqueda con Validación

```python
from jarvis.search import GlobalSearch
from jarvis.security import PermissionLevel

# Crear con nivel de seguridad SAFE
search = GlobalSearch(permission_level=PermissionLevel.SAFE)

# Buscar archivos
results = search.search(
    query='',
    mode=SearchMode.METADATA,
    path='/path/to/your/project',
    max_results=100
)

# Los siguientes archivos se filtran automáticamente:
# - /path/to/your/project/.env                    → bloqueado (credentials)
# - /path/to/your/project/.ssh/id_rsa             → bloqueado (credentials)
# - /path/to/your/project/AppData/Local/Temp/*    → bloqueado (system_cache)

# Solo aparecen archivos permitidos
print(f"Safe results: {len(results)}")
```

## Niveles de Permisos

| Nivel | READ | SEARCH | EXECUTE | WRITE | DELETE | SYSTEM |
|-------|------|--------|---------|-------|--------|--------|
| SAFE | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| NORMAL | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| ELEVATED | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| ADMIN | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

**Nota:** GlobalSearch solo requiere `Permission.READ`, por lo que funciona con todos los niveles.

## Patrones de Búsqueda Avanzados

### Regex en Content Search

```python
from jarvis.search import GlobalSearch, SearchMode

search = GlobalSearch()

# Buscar funciones que empiezan con "test_"
results = search.search(
    query=r'def test_\w+',
    mode=SearchMode.CONTENT,
    path='/path/to/your/project/Proyectos/RAG/tests',
    extensions=['.py'],
    max_results=20
)

# Buscar imports de jarvis
results = search.search(
    query=r'from jarvis\.\w+ import',
    mode=SearchMode.CONTENT,
    extensions=['.py'],
    max_results=50
)

# Buscar clases
results = search.search(
    query=r'class \w+:',
    mode=SearchMode.CONTENT,
    extensions=['.py']
)
```

### Wildcards en Metadata Search

```python
from jarvis.search import GlobalSearch, SearchMode

search = GlobalSearch()

# Todo lo que empiece con "test_"
results = search.search(
    query='test_',
    mode=SearchMode.METADATA,
    extensions=['.py']
)

# Todo lo que termine en "_manager"
results = search.search(
    query='_manager',
    mode=SearchMode.METADATA,
    extensions=['.py']
)
```

### Búsqueda Case-Insensitive

```python
# Content search case-insensitive
results = search.search(
    query='SECURITYMANAGER',  # Encuentra "SecurityManager"
    mode=SearchMode.CONTENT,
    case_sensitive=False
)

# Metadata search (siempre case-insensitive por defecto)
results = search.search(
    query='README',  # Encuentra "readme.md", "README.MD", etc.
    mode=SearchMode.METADATA
)
```

### Búsqueda Whole Word

```python
# Buscar "log" como palabra completa (no "logger", "logging")
results = search.search(
    query='log',
    mode=SearchMode.CONTENT,
    whole_word=True,
    extensions=['.py']
)
```

## Estadísticas y Monitoreo

```python
from jarvis.search import GlobalSearch

search = GlobalSearch()

# Obtener info del motor de búsqueda
stats = search.get_stats()

print(f"Metadata Engine: {stats['metadata_engine']}")
# Output: "Everything" o "Python Glob"

print(f"Content Engine: {stats['content_engine']}")
# Output: "Ripgrep" o "Python Regex"

print(f"Permission Level: {stats['security']['permission_level']}")
# Output: "NORMAL"

print(f"Security Stats:")
security_stats = stats['security']['stats']
print(f"  Total operations: {security_stats['total_operations']}")
print(f"  Allowed: {security_stats['allowed']}")
print(f"  Denied: {security_stats['denied']}")
```

## Performance Tips

### 1. Usar Everything CLI (Windows)

Diferencia de velocidad para metadata search:

| Método | Archivos | Tiempo |
|--------|----------|--------|
| Python Glob | 10,000 | ~2.5s |
| Everything CLI | 10,000 | ~0.02s |

**Mejora:** 100x más rápido

### 2. Usar Ripgrep

Diferencia de velocidad para content search:

| Método | Archivos | Tiempo |
|--------|----------|--------|
| Python Regex | 1,000 | ~15s |
| Ripgrep | 1,000 | ~0.5s |

**Mejora:** 30x más rápido

### 3. Limitar Resultados

```python
# Malo: buscar todo
results = search.search(query='', max_results=10000)

# Bueno: limitar desde el inicio
results = search.search(query='', max_results=50)
```

### 4. Filtrar por Extensión

```python
# Malo: buscar en todos los archivos
results = search.search(
    query='SecurityManager',
    mode=SearchMode.CONTENT
)

# Bueno: solo en archivos Python
results = search.search(
    query='SecurityManager',
    mode=SearchMode.CONTENT,
    extensions=['.py']
)
```

### 5. Especificar Path

```python
# Malo: buscar en todo el home
results = search.search(query='test')

# Bueno: especificar directorio
results = search.search(
    query='test',
    path='/path/to/your/project/Proyectos/RAG'
)
```

## Tests

Ejecutar suite completa de tests:

```bash
cd /path/to/your/project\Proyectos\RAG
python tests/test_global_search.py
```

**Tests incluidos:**
- test_metadata_search() - MetadataSearch básico
- test_content_search() - ContentSearch básico
- test_global_search_metadata_mode() - GlobalSearch METADATA
- test_global_search_content_mode() - GlobalSearch CONTENT
- test_global_search_hybrid_mode() - GlobalSearch HYBRID
- test_global_search_security_filtering() - Filtrado de seguridad
- test_global_search_recent_files() - Archivos recientes
- test_global_search_in_file() - Búsqueda en archivo específico
- test_global_search_by_extension() - Búsqueda por extensión
- test_global_search_stats() - Estadísticas

**Resultado esperado:**
```
RESULTS: 10 passed, 0 failed
```

## Troubleshooting

### Problema: "Everything CLI not found"

**Síntoma:** Búsquedas metadata lentas

**Solución:**
1. Instalar Everything: https://www.voidtools.com/
2. Añadir `es.exe` al PATH
3. Verificar: `es.exe --version`
4. Reiniciar Python

### Problema: "Ripgrep not found"

**Síntoma:** Búsquedas content lentas

**Solución:**
1. Instalar Ripgrep: `choco install ripgrep`
2. Verificar: `rg --version`
3. Reiniciar Python

### Problema: "Access denied" para archivo legítimo

**Solución:** Verificar `allow_list.yaml`:

```yaml
indexed_paths:
  custom:
    - path: "C:/MiCarpeta"
      recursive: true
      priority: "HIGH"
```

### Problema: No encuentra archivos que existen

**Causas posibles:**
1. Archivo no está en `indexed_paths` → Añadir a `allow_list.yaml`
2. Archivo match con `deny_list.yaml` → Verificar patrones
3. Nivel de permisos insuficiente → Aumentar `PermissionLevel`
4. Extension no indexable → Verificar `indexable_types`

**Debug:**
```python
from jarvis.search import GlobalSearch

search = GlobalSearch(permission_level=PermissionLevel.ADMIN)

# Habilitar logging debug
import logging
logging.basicConfig(level=logging.DEBUG)

# Intentar búsqueda
results = search.search(...)
# Revisar logs para ver por qué se filtra
```

## Integración con RAG Pipeline

El sistema de búsqueda está diseñado para trabajar junto con el RAG pipeline:

```python
from rag_pipeline import RAGPipeline
from jarvis.search import GlobalSearch, SearchMode

# Crear instancias
pipeline = RAGPipeline()
search = GlobalSearch()

# 1. Buscar documentos relevantes
docs = search.search(
    query='security',
    mode=SearchMode.HYBRID,
    path='/path/to/your/project/Documents',
    extensions=['.pdf', '.txt', '.md'],
    max_results=20
)

# 2. Ingestar en RAG
file_paths = [doc['path'] for doc in docs if doc['type'] == 'metadata']
result = pipeline.ingest(file_paths)

print(f"Ingested {result['chunks']} chunks from {len(file_paths)} documents")

# 3. Hacer query sobre documentos ingresados
answer = pipeline.query("What are the security best practices?")
print(answer)
```

## Roadmap

- [ ] Integración con Windows Search (alternativa a Everything)
- [ ] Búsqueda fuzzy (aproximada)
- [ ] Soporte para búsqueda en PDFs
- [ ] Búsqueda semántica usando embeddings
- [ ] Cache de resultados frecuentes
- [ ] UI web para búsqueda interactiva
- [ ] Integración con IDE (VS Code extension)

## Ver También

- [SECURITY_INTEGRATION.md](SECURITY_INTEGRATION.md) - Integración de seguridad en RAG
- [jarvis/security/README.md](jarvis/security/README.md) - Sistema de seguridad
- [JARVIS_FULL_SYSTEM_PROPOSAL.md](JARVIS_FULL_SYSTEM_PROPOSAL.md) - Propuesta completa JARVIS
- [Everything CLI Docs](https://www.voidtools.com/support/everything/command_line_interface/)
- [Ripgrep User Guide](https://github.com/BurntSushi/ripgrep/blob/master/GUIDE.md)
