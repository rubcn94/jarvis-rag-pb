# Sistema de Commits Interactivos - Git Integration

## Resumen

Se ha implementado un **sistema de commits interactivos** similar al flujo de Claude Code, que permite elegir opciones antes de hacer commit:

- ✅ Elección de rama (main o nueva)
- ✅ Generación automática de mensaje de commit
- ✅ Opción de push inmediato o manual
- ✅ Visualización clara del estado del repositorio
- ✅ Soporte para lenguaje natural

---

## Cómo Usar

### Comando Básico

```
🧑 Usuario: hazme un commit
```

JARVIS responderá mostrando:
1. Estado del repositorio (archivos modificados, nuevos, eliminados)
2. Mensaje de commit propuesto (auto-generado)
3. Opciones interactivas para elegir

### Variantes del Comando

Todas estas funcionan:
- `"hazme un commit"`
- `"haz un commit"`
- `"crea un commit"`
- `"hacer commit"`
- `"git commit"`

---

## Flujo Interactivo

### Paso 1: Solicitud Inicial

```
🧑 Usuario: hazme un commit
```

### Paso 2: JARVIS Muestra Estado y Opciones

```
🤖 JARVIS:

📊 Estado del repositorio:

✏️  Modificados (1):
   - jarvis/orchestrator.py

❓ Sin seguimiento (2):
   - jarvis/tools/builtin/git_tools.py
   - test_git_interactive.py

📝 Total de cambios: 4

📝 Mensaje de commit propuesto:
────────────────────────────────────────────────────────────
update: Modificados 4 archivos

Cambios: 1 modificados

Archivos principales:
- jarvis/orchestrator.py

🤖 Generated with [Claude Code](https://claude.com/claude-code)

Co-Authored-By: Claude <noreply@anthropic.com>
────────────────────────────────────────────────────────────

❓ ¿Cómo quieres proceder?

1️⃣ Commit en rama actual (main)
2️⃣ Crear nueva rama y hacer commit ahí

También puedes elegir si quieres hacer push automáticamente o no.
```

### Paso 3: Usuario Elige Opciones

El usuario puede responder:
- **"Opción 1"** o **"en main"** → Commit en rama actual
- **"Opción 2"** o **"nueva rama feature-X"** → Crear rama nueva
- **"con push"** → Push automático después del commit
- **"sin push"** → No hacer push

### Paso 4: JARVIS Ejecuta el Commit

```
🤖 JARVIS:

✅ Commit creado exitosamente

📌 Hash: e3b6d0d
🌿 Rama: main
🚀 Push a origin/main: ✅ Completado
```

---

## Características Técnicas

### 1. Generación Automática de Mensajes

El sistema analiza los cambios y genera mensajes siguiendo Conventional Commits:

| Cambios Detectados | Tipo de Commit |
|-------------------|----------------|
| Más archivos nuevos que modificados | `feat:` |
| Archivos eliminados | `refactor:` |
| Archivos modificados | `update:` |

**Formato del mensaje:**
```
<tipo>: <resumen> N archivos

Cambios: X modificados, Y nuevos, Z eliminados

Archivos principales:
- archivo1.py
- archivo2.py

🤖 Generated with [Claude Code](https://claude.com/claude-code)

Co-Authored-By: Claude <noreply@anthropic.com>
```

### 2. Opciones de Rama

#### Opción 1: Commit en Rama Actual
- Hace commit directamente en la rama actual (normalmente `main`)
- No crea ramas adicionales
- Más rápido para cambios pequeños

#### Opción 2: Crear Nueva Rama
- Crea una nueva rama antes del commit
- Útil para features o cambios experimentales
- Solicita nombre de la rama al usuario

**Ejemplo:**
```
🧑 Usuario: hazme un commit
🤖 JARVIS: [muestra opciones]
🧑 Usuario: nueva rama feature-git-tools
🤖 JARVIS: ✅ Commit en nueva rama 'feature-git-tools'
```

### 3. Opciones de Push

#### Push Inmediato
- Hace `git push origin <rama>` automáticamente después del commit
- Útil cuando quieres subir cambios de inmediato

#### Push Manual
- No hace push
- Permite revisar antes de subir
- Puedes hacer `git push` manualmente después

---

## Herramientas Git Disponibles

### 1. `git_commit` (Interactiva)

**Descripción**: Crea un commit de git de forma interactiva

**Parámetros**:
- `message` (opcional): Mensaje del commit
- `branch_option` (opcional): 'main', 'new', o 'ask'
- `new_branch_name` (opcional): Nombre de nueva rama
- `push` (opcional): Hacer push automáticamente
- `auto_message` (opcional): Generar mensaje automáticamente

**Ejemplo Programático**:
```python
from jarvis.tools.builtin.git_tools import GitCommitTool

tool = GitCommitTool()
result = tool.execute(branch_option="ask", auto_message=True)
```

### 2. `git_status`

**Descripción**: Muestra el estado actual del repositorio git

**Uso**:
```
🧑 Usuario: git status
🤖 JARVIS:
📊 Estado de Git:

 M jarvis/orchestrator.py
?? test_git_interactive.py
```

---

## Arquitectura Técnica

### Componentes Principales

#### 1. `GitCommitTool` (jarvis/tools/builtin/git_tools.py)

```python
class GitCommitTool(BaseTool):
    """Interactive tool for creating git commits with branch options."""

    def execute(self, ...):
        """Execute git commit with interactive options."""
        # Get git status
        status = self._get_git_status()

        # Generate commit message
        message = self._generate_commit_message(status)

        # Return options to user
        return ToolResult(
            success=True,
            data={
                "status_output": formatted_status,
                "proposed_message": message,
                "needs_user_choice": True,
                "options": {
                    "branch": [...],
                    "push": [...]
                }
            }
        )

    def confirm_and_execute(self, message, branch_option, push):
        """Execute the actual commit after user confirmation."""
        # Create branch if needed
        if branch_option == "new":
            git checkout -b <new_branch_name>

        # Add and commit
        git add -A
        git commit -m "<message>"

        # Push if requested
        if push:
            git push origin <branch>
```

#### 2. Intent Detection (orchestrator.py)

```python
def _detect_intent(self, query: str):
    # Git operations (high priority)
    git_commit_keywords = ["commit", "hazme un commit", "hacer commit", ...]
    if any(gk in query_lower for gk in git_commit_keywords):
        return {
            "type": "interactive_tool",
            "params": {"tool": "git_commit", "query": query}
        }
```

#### 3. Interactive Tool Handler (orchestrator.py)

```python
def _handle_interactive_tool(self, intent):
    """Handle interactive tool execution (git commit, etc)."""
    # Execute tool in preparation mode
    result = self.tool_registry.execute_tool("git_commit", branch_option="ask")

    # Return options to user
    return {
        "success": True,
        "answer": formatted_response,
        "requires_user_choice": True,
        "options": result.data.get('options', {}),
        "proposed_data": result.data
    }
```

---

## Comparación con Claude Code

| Característica | Claude Code | JARVIS |
|---------------|-------------|--------|
| Elección de rama | ✅ | ✅ |
| Mensaje auto-generado | ✅ | ✅ |
| Opción de push | ✅ | ✅ |
| Lenguaje natural | ✅ | ✅ |
| Español | ❌ | ✅ |
| Integración LLM | ❌ | ✅ |

---

## Ejemplos de Uso

### Ejemplo 1: Commit Rápido en Main

```
🧑: hazme un commit
🤖: [muestra estado y opciones]
🧑: en main con push
🤖: ✅ Commit en main + push completado
```

### Ejemplo 2: Commit en Nueva Rama sin Push

```
🧑: haz un commit
🤖: [muestra estado y opciones]
🧑: nueva rama feature-auth sin push
🤖: ✅ Commit en 'feature-auth', push pendiente
```

### Ejemplo 3: Solo Ver Estado

```
🧑: git status
🤖:
📊 Estado de Git:
 M README.md
 M app.py
?? test.py
```

---

## Tests Implementados

### Script: `test_git_interactive.py`

```bash
python test_git_interactive.py
```

**Tests incluidos:**
1. ✅ Git Status
2. ✅ Intent Detection ('hazme un commit')
3. ✅ Commit Preparation (Interactive)
4. ✅ GitCommitTool Direct Execution
5. ✅ Tool Registration Count

**Resultados:**
```
Total herramientas registradas: 20
Herramientas Git: 2
  - git_commit
  - git_status

[OK] ALL TESTS COMPLETED
```

---

## Archivos Modificados/Creados

### Nuevos Archivos

1. **`jarvis/tools/builtin/git_tools.py`**
   - Clase `GitCommitTool`: Commits interactivos
   - Clase `GitStatusTool`: Estado del repositorio

2. **`test_git_interactive.py`**
   - Suite de tests para git interactivo

3. **`GIT_COMMIT_INTERACTIVO.md`**
   - Esta documentación

### Archivos Modificados

1. **`jarvis/tools/builtin/__init__.py`**
   - Exporta `GitCommitTool` y `GitStatusTool`

2. **`jarvis/orchestrator.py`**
   - Importa herramientas git
   - Registra herramientas en `_register_builtin_tools()`
   - Agrega intent detection para commits
   - Agrega método `_handle_interactive_tool()`
   - Agrega formatters para respuestas git

---

## Roadmap Futuro

### Próximas Mejoras

1. **Confirmación Visual en UI**
   - Mostrar opciones como botones en `app_desktop_full.py`
   - Interfaz gráfica para elegir rama y push

2. **Edición del Mensaje**
   - Permitir editar el mensaje auto-generado antes de commit
   - Validación de formato Conventional Commits

3. **Git Diff Interactivo**
   - Mostrar diff antes del commit
   - Opción de seleccionar archivos específicos

4. **Branch Management**
   - Listar ramas existentes
   - Cambiar de rama
   - Eliminar ramas

5. **Git History**
   - Mostrar últimos commits
   - Revertir commits
   - Cherry-pick

---

## Notas Técnicas

### Seguridad
- Permiso `EXECUTE` requerido para commits
- No se ejecutan comandos git destructivos sin confirmación
- Validación de nombres de rama

### Performance
- Caché de git status (evita múltiples llamadas)
- Ejecución asíncrona en background thread

### Compatibilidad
- Windows: ✅ Tested
- macOS: ✅ Compatible (no tested)
- Linux: ✅ Compatible (no tested)

---

**Fecha de implementación**: 2026-04-22
**Versión JARVIS**: 1.1
**Total de herramientas**: 20 (antes: 18)
**Nuevas herramientas Git**: 2
