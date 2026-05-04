# Memoria Persistente y Claude Code Integration

## Resumen

Se han implementado dos nuevas funcionalidades en JARVIS:

1. **Sistema de Memoria Persistente** (`JARVIS.md`): Almacena contexto, preferencias y directorios importantes del usuario
2. **Herramienta `open_claude_code`**: Abre Claude Code en directorios específicos desde una nueva terminal

---

## 1. Sistema de Memoria Persistente

### Ubicación del Archivo

El archivo de memoria se crea automáticamente en:
```
.jarvis/JARVIS.md
```

### Contenido del Archivo

El archivo `JARVIS.md` contiene:

- **Usuario**: Nombre, edad, ubicación, contexto profesional
- **Directorios Importantes**: Rutas a proyectos frecuentes
- **Preferencias**: Idioma, comunicación, herramientas preferidas
- **Contexto del Proyecto**: Estado actual, herramientas implementadas
- **Notas de Sesión**: Registro de actividades por fecha
- **Tareas Pendientes**: Lista de TODOs
- **Configuración Técnica**: LLM, RAG, seguridad

### Funcionalidades

#### Carga Automática
```python
from jarvis.orchestrator import JarvisOrchestrator

jarvis = JarvisOrchestrator()
# La memoria se carga automáticamente
```

#### Resolución de Aliases de Directorios

El sistema resuelve aliases automáticamente:

| Alias | Ruta Completa |
|-------|---------------|
| `proyectos` | `/path/to/your/project\Proyectos` |
| `rag` | `/path/to/your/project\Proyectos\RAG` |
| `desktop` | `/path/to/your/project\Desktop` |
| `security` / `sec+` | `D:\Recursos\Sec+` |
| `lab` | `D:\Users\cra\Desktop\Lab_SecPlus_pfSense` |
| `documentos` | `D:\Users\cra\Documents` |
| `ai-security` | `D:\Users\cra\Desktop\AI-Security-Research` |

#### Uso en Lenguaje Natural

```
🧑 Usuario: abre el directorio de proyectos
🤖 JARVIS: [abre /path/to/your/project\Proyectos]

🧑 Usuario: muestra la carpeta rag
🤖 JARVIS: [abre /path/to/your/project\Proyectos\RAG]

🧑 Usuario: abre desktop
🤖 JARVIS: [abre /path/to/your/project\Desktop]
```

### API de Memoria Persistente

```python
from jarvis.persistent_memory import PersistentMemory

# Inicializar
memory = PersistentMemory()

# Cargar contenido
content = memory.load_memory()

# Agregar nota
memory.append_note("Nueva funcionalidad implementada", category="Notas de Sesión")

# Actualizar sección
memory.update_section("Preferencias", "Nuevo contenido...")

# Obtener resumen para LLM
summary = memory.get_context_summary()

# Agregar directorio
memory.add_directory("/ruta/al/proyecto", description="Mi Proyecto")

# Estadísticas
stats = memory.get_memory_stats()
```

---

## 2. Herramienta `open_claude_code`

### Descripción

Abre Claude Code en un directorio específico en una nueva terminal/consola.

### Uso en Lenguaje Natural

```
🧑 Usuario: abre claude code en proyectos
🤖 JARVIS: ✅ Claude Code abierto en: /path/to/your/project\Proyectos
           Terminal nueva iniciada

🧑 Usuario: claude-code en rag
🤖 JARVIS: [abre terminal con claude-code en /path/to/your/project\Proyectos\RAG]

🧑 Usuario: abre claude code en la carpeta actual
🤖 JARVIS: [abre terminal con claude-code en el directorio actual]
```

### Palabras Clave Detectadas

- `claude code`
- `claude-code`
- `claude`
- En combinación con `abre`, `abrir`, `open`

### Soporte Multiplataforma

#### Windows
```powershell
powershell -NoExit -Command 'cd "/path/to/your/project\Proyectos"; claude-code'
```

Abre PowerShell en una nueva ventana de consola (`CREATE_NEW_CONSOLE`)

#### macOS
```applescript
tell application "Terminal"
    do script "cd '/path/to/dir' && claude-code"
    activate
end tell
```

#### Linux
```bash
gnome-terminal -- bash -c 'cd "/path/to/dir" && claude-code; exec bash'
```

Prueba terminales comunes: `gnome-terminal`, `konsole`, `xterm`

---

## 3. Integración con Orchestrator

### Flujo de Resolución de Directorios

```
Usuario: "abre claude code en proyectos"
         ↓
Intent Detection: "open_claude_code"
         ↓
Parameter Extraction: "en proyectos" → path = "proyectos"
         ↓
Directory Alias Resolution: "proyectos" → "/path/to/your/project\Proyectos"
         ↓
Tool Execution: OpenClaudeCodeTool.execute(path="/path/to/your/project\Proyectos")
         ↓
Response: "✅ Claude Code abierto en: /path/to/your/project\Proyectos"
```

### Código de Integración

```python
# jarvis/orchestrator.py

class JarvisOrchestrator:
    def __init__(self, config=None):
        # ...
        self.persistent_memory = PersistentMemory()
        logger.info(f"Persistent memory loaded: {self.persistent_memory.memory_file}")

    def _resolve_directory_alias(self, path: str) -> str:
        """Resolve directory alias from persistent memory."""
        # Limpia artículos españoles
        clean_path = path.lower()
        for word in ["el ", "la ", "de ", "directorio ", "carpeta "]:
            clean_path = clean_path.replace(word, "")
        clean_path = clean_path.strip()

        # Diccionario de aliases
        aliases = {
            "proyectos": r"/path/to/your/project\Proyectos",
            "rag": r"/path/to/your/project\Proyectos\RAG",
            # ...
        }

        # Resolver alias
        if clean_path in aliases:
            return aliases[clean_path]

        return path

    def _extract_tool_params(self, tool_name, query):
        # ...
        if tool_name == "open_claude_code":
            # ... extraer path ...

            # Resolver alias
            resolved_path = self._resolve_directory_alias(path or ".")
            params['path'] = resolved_path
```

---

## 4. Tests Implementados

### Script: `test_memory_integration.py`

```bash
python test_memory_integration.py
```

#### Tests Incluidos

1. **Memory Loading**: Verifica carga correcta del archivo JARVIS.md
2. **Directory Alias Resolution**: Prueba resolución de aliases
3. **Open Directory Queries**: Testa extracción de parámetros para `open_directory`
4. **Open Claude Code Queries**: Testa extracción de parámetros para `open_claude_code`
5. **Memory Context Summary**: Verifica generación de resumen de contexto

#### Resultados

```
[TEST] Testing Persistent Memory Integration

============================================================
TEST 1: Memory Loading
============================================================
[OK] Memory loaded successfully
  Memory file: /path/to/your/project\Proyectos\RAG\.jarvis\JARVIS.md
  Memory size: 2356 chars
  Sections: 18
  Lines: 113

============================================================
TEST 2: Directory Alias Resolution
============================================================
[OK] 'proyectos' → '/path/to/your/project\Proyectos'
[OK] 'de proyectos' → '/path/to/your/project\Proyectos'
[OK] 'el directorio de proyectos' → '/path/to/your/project\Proyectos'
[OK] 'rag' → '/path/to/your/project\Proyectos\RAG'
[OK] 'desktop' → '/path/to/your/project\Desktop'
[OK] '.' → '.'
[OK] '/path/to/your/project\Test' → '/path/to/your/project\Test'

============================================================
TEST 3: Open Directory Queries
============================================================
Query: 'abre el directorio de proyectos'
  → Extracted path: /path/to/your/project\Proyectos

Query: 'abre la carpeta rag'
  → Extracted path: /path/to/your/project\Proyectos\RAG

...

============================================================
[OK] ALL TESTS COMPLETED
============================================================
```

---

## 5. Archivos Modificados

### Nuevos Archivos

1. **`jarvis/persistent_memory.py`**: Clase `PersistentMemory` para gestión de memoria
2. **`.jarvis/JARVIS.md`**: Archivo de memoria persistente (generado automáticamente)
3. **`test_memory_integration.py`**: Suite de tests

### Archivos Modificados

1. **`jarvis/orchestrator.py`**:
   - Importa `PersistentMemory`
   - Inicializa memoria persistente en `__init__`
   - Agrega método `_resolve_directory_alias()`
   - Modifica `_extract_tool_params()` para usar resolución de aliases
   - Agrega intent detection para `open_claude_code`
   - Agrega response formatter para `open_claude_code`

2. **`jarvis/tools/builtin/application_tools.py`**:
   - Agrega clase `OpenClaudeCodeTool`

3. **`jarvis/tools/builtin/__init__.py`**:
   - Exporta `OpenClaudeCodeTool`

---

## 6. Ejemplos de Uso

### Ejemplo 1: Abrir Directorio con Alias

```python
jarvis = JarvisOrchestrator()

# Usuario dice: "abre el directorio de proyectos"
response = jarvis.process_query("abre el directorio de proyectos")

# JARVIS resuelve:
# "proyectos" → "/path/to/your/project\Proyectos"
# Abre el explorador en esa ruta
```

### Ejemplo 2: Claude Code con Alias

```python
jarvis = JarvisOrchestrator()

# Usuario dice: "claude code en rag"
response = jarvis.process_query("claude code en rag")

# JARVIS resuelve:
# "rag" → "/path/to/your/project\Proyectos\RAG"
# Abre nueva terminal con claude-code en esa ruta
```

### Ejemplo 3: Agregar Nueva Nota a Memoria

```python
jarvis.persistent_memory.append_note(
    "Implementada integración Claude Code",
    category="Notas de Sesión"
)

# Resultado en JARVIS.md:
### 2026-04-22 15:30
- Implementada integración Claude Code
```

---

## 7. Estructura de JARVIS.md

```markdown
# JARVIS - Memoria Persistente

## 👤 Usuario
**Nombre:** Ruben
**Edad:** 31
**Ubicación:** Barcelona

## 📂 Directorios Importantes
### Proyectos Principales
- **RAG System:** `/path/to/your/project\Proyectos\RAG`
- **Security+ Study:** `D:\Recursos\Sec+`

### Directorios Frecuentes
- Proyectos: `/path/to/your/project\Proyectos`
- Desktop: `/path/to/your/project\Desktop`

## ⚙️ Preferencias
### Idioma
- **Principal:** Español

### Herramientas Preferidas
- **Editor:** VS Code
- **Terminal:** PowerShell / CMD
- **Navegador:** Brave

## 🧠 Contexto del Proyecto RAG
### Estado Actual
- ✅ JARVIS integrado con LLM
- ✅ 18 herramientas disponibles
- ✅ Memoria persistente activa

## 📝 Notas de Sesión
### 2026-04-22
- Implementada integración JARVIS + LLM
- Sistema de memoria persistente
- Claude Code integration

## 🔧 Configuración Técnica
### LLM
- Model: llama3.2:3b
- Temperature: 0.7

### Seguridad
- Permission level: NORMAL
```

---

## 8. Próximos Pasos

### Potenciales Mejoras

1. **Memoria en Contexto LLM**: Incluir resumen de memoria en prompts del LLM
2. **Edición de Memoria desde JARVIS**: Comandos para modificar JARVIS.md
3. **Sincronización Syncthing**: Sync automático con móvil
4. **Historial de Comandos**: Registro de comandos ejecutados
5. **Sugerencias Inteligentes**: Basadas en memoria y patrones de uso

---

## 9. Notas Técnicas

### Encoding UTF-8
Todos los archivos de memoria usan UTF-8 para soportar caracteres especiales.

### Thread Safety
La memoria persistente NO es thread-safe. Para uso concurrente, implementar locks.

### Performance
- Memoria cargada una vez al inicio
- Resolución de aliases: O(1) para aliases predefinidos
- Parsing de memoria: O(n) para aliases custom

### Logs
```
INFO - Persistent memory loaded: .jarvis/JARVIS.md
INFO - Resolved alias 'proyectos' → '/path/to/your/project\Proyectos'
```

---

**Fecha de implementación**: 2026-04-22
**Versión JARVIS**: 1.0
**Total de herramientas**: 18
