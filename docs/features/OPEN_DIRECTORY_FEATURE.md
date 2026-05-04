# Nueva Funcionalidad: Abrir Directorios con JARVIS

## ✅ Implementado

JARVIS ahora puede **abrir directorios/carpetas** en el explorador de archivos mediante comandos en lenguaje natural.

---

## 🎯 Ejemplos de Uso

### En la Aplicación Desktop (`app_desktop_full.py`)

```
🧑 Usuario: abre el directorio /path/to/your/project\Proyectos
🤖 JARVIS: ✅ Directorio abierto: /path/to/your/project\Proyectos
```

```
🧑 Usuario: abre la carpeta actual
🤖 JARVIS: ✅ Directorio abierto: /path/to/your/project\Proyectos\RAG
```

```
🧑 Usuario: muestra el directorio .
🤖 JARVIS: ✅ Directorio abierto: /path/to/your/project\Proyectos\RAG
```

```
🧑 Usuario: abre la carpeta /path/to/your/project/Desktop
🤖 JARVIS: ✅ Directorio abierto: /path/to/your/project\Desktop
```

---

## 🔧 Comandos Soportados

### Keywords de Acción
- `abre` / `abrir`
- `open`
- `muestra` / `mostrar`

### Keywords de Objeto
- `directorio`
- `carpeta`
- `folder`
- `directory`

### Rutas Especiales
- `actual` / `current` → Abre el directorio actual (`.`)
- `.` → Directorio actual
- `..` → Directorio padre
- Rutas absolutas: `/path/to/your/project\Proyectos`
- Rutas relativas: `docs/`, `../parent/`

---

## 📝 Sintaxis Válidas

| Comando | Resultado |
|---------|-----------|
| `abre el directorio /path/to/your/project\Proyectos` | ✅ Abre `/path/to/your/project\Proyectos` |
| `abre la carpeta actual` | ✅ Abre directorio actual |
| `muestra el directorio .` | ✅ Abre directorio actual |
| `open folder /path/to/your/project/Desktop` | ✅ Abre Desktop |
| `abre directorio ..` | ✅ Abre directorio padre |

---

## ⚙️ Detalles Técnicos

### Archivos Modificados

1. **`jarvis/tools/builtin/application_tools.py`**
   - Añadida clase `OpenDirectoryTool`
   - Usa `os.startfile()` en Windows
   - Usa `open` en macOS
   - Usa `xdg-open` en Linux

2. **`jarvis/tools/builtin/__init__.py`**
   - Exportada `OpenDirectoryTool`

3. **`jarvis/orchestrator.py`**
   - Registrada herramienta en `_register_builtin_tools()`
   - Añadida detección de intent para directorios
   - Añadido extractor de parámetros `_extract_tool_params()`
   - Añadido formateador de respuesta `_format_tool_response()`

### Permisos Requeridos

- **Permission.READ** - Solo lectura, no ejecuta código
- Categoría: `file`

---

## 🧪 Tests

**Script de prueba:** `test_open_directory.py`

```bash
python test_open_directory.py
```

**Resultados esperados:**
```
✅ Test 1: Directorio específico → OK
✅ Test 2: Carpeta actual → OK
✅ Test 3: Directorio con punto → OK
```

---

## 🚀 Integración con LLM

Cuando uses **lenguaje natural** (sin keywords exactas), el LLM puede **razonar** y usar la herramienta:

```
🧑 Usuario: necesito ver mis proyectos
🤖 JARVIS: [LLM razona] → Ejecuta open_directory con path=/path/to/your/project\Proyectos
```

**Nota:** Esto depende de que el LLM tenga acceso a las herramientas registradas. Actualmente JARVIS usa detección de keywords, pero en el futuro podría integrarse con function calling.

---

## 📊 Estadísticas

**Total de herramientas JARVIS:** 17 (antes: 16)

| Categoría | Herramientas |
|-----------|--------------|
| File | 4 (read, list, info, **open_directory**) |
| System | 3 (info, processes, process_info) |
| Application | 2 (open, close) |
| Search | 3 (files, content, hybrid) |
| RAG | 5 (ingest, search, list, delete, stats) |

---

## ❓ Preguntas Frecuentes

### ¿Funciona en todos los sistemas operativos?

✅ **Sí**
- Windows: Usa `os.startfile()`
- macOS: Usa `subprocess.Popen(['open', path])`
- Linux: Usa `subprocess.Popen(['xdg-open', path])`

### ¿Puedo abrir directorios de red?

✅ **Sí**, siempre que la ruta sea accesible:
```
abre el directorio \\servidor\compartido
```

### ¿Qué pasa si el directorio no existe?

❌ JARVIS responde:
```
Error ejecutando herramienta 'open_directory': Directorio no encontrado: /ruta/inexistente
```

### ¿Puedo abrir archivos con esta herramienta?

❌ **No**. `open_directory` solo abre carpetas.
- Para archivos, usa la herramienta `read_file`
- O pide "abre notepad" para abrir un editor

---

## 🔜 Mejoras Futuras (Opcional)

1. **Seleccionar archivo en explorador**
   ```
   abre el directorio de config.json y selecciónalo
   ```

2. **Abrir múltiples carpetas**
   ```
   abre los directorios C:\Proyectos y C:\Desktop
   ```

3. **Integración con function calling LLM**
   - El LLM decide automáticamente usar `open_directory`
   - Sin necesidad de keywords específicas

---

## ✅ Conclusión

**JARVIS ahora puede abrir directorios** mediante comandos en lenguaje natural.

**Pruébalo en la app:**
```bash
python app_desktop_full.py
```

**Comandos de ejemplo:**
- `abre el directorio /path/to/your/project\Proyectos`
- `abre la carpeta actual`
- `muestra el directorio de trabajo`

**Todo funciona correctamente.** ✨
