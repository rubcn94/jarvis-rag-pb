# 📊 Guía del Visor de Logs de JARVIS

**Última actualización:** 2026-05-02

---

## 🎯 Visión General

JARVIS ahora tiene **3 formas** de ver los logs en tiempo real con colores y filtros.

---

## 🚀 Opción 1: Visor Simple (Recomendado)

**Script:** `ver_logs.bat`

### Uso Básico

```bat
# Ver todos los logs en tiempo real
ver_logs.bat

# Solo errores
ver_logs.bat error

# Solo warnings
ver_logs.bat warning

# Logs del daemon de voz
ver_logs.bat daemon

# Logs del RAG
ver_logs.bat rag

# Filtrar por módulo específico
ver_logs.bat orchestrator
```

### Ejemplos Prácticos

**Depurar comandos de voz:**
```bat
ver_logs.bat daemon
```

**Buscar errores:**
```bat
ver_logs.bat error
```

**Ver qué hace el orchestrator:**
```bat
ver_logs.bat orchestrator
```

---

## 🎨 Opción 2: Visor Avanzado (Línea de comandos)

**Script:** `python bin/log_viewer.py`

### Uso Completo

```bash
# Ver todos los logs
python bin/log_viewer.py

# Solo errores
python bin/log_viewer.py --level ERROR

# Solo warnings y críticos
python bin/log_viewer.py --level WARNING

# Filtrar por módulo
python bin/log_viewer.py --module orchestrator
python bin/log_viewer.py --module smart_launcher

# Ver logs del daemon
python bin/log_viewer.py --file daemon

# Sin timestamps (más compacto)
python bin/log_viewer.py --no-timestamp

# Sin nombres de módulo
python bin/log_viewer.py --no-module

# Mostrar solo últimas 50 líneas al inicio
python bin/log_viewer.py --lines 50
```

### Combinaciones Útiles

**Errores del orchestrator:**
```bash
python bin/log_viewer.py --level ERROR --module orchestrator
```

**Debug de smart_launcher:**
```bash
python bin/log_viewer.py --module smart_launcher --lines 10
```

**Todo del daemon sin timestamps:**
```bash
python bin/log_viewer.py --file daemon --no-timestamp
```

---

## 📺 Opción 3: Dashboard Multipanel

**Script:** `ver_dashboard.bat`

### Características

- **3 paneles simultáneos:**
  - 🟢 JARVIS Main (últimas 10 líneas)
  - 🎤 Voice Daemon (últimas 10 líneas)
  - 📚 RAG System (últimas 5 líneas)

- **Actualización automática** cada 1 segundo
- **Colores** por nivel de log
- **Ideal** para monitoreo general

### Uso

```bat
# Abrir dashboard
ver_dashboard.bat

# Presiona Ctrl+C para salir
```

---

## 🎨 Colores de Log

| Nivel      | Color    | Uso                        |
|------------|----------|----------------------------|
| `DEBUG`    | Cyan     | Información de depuración  |
| `INFO`     | Green    | Información general        |
| `WARNING`  | Yellow   | Advertencias               |
| `ERROR`    | Red      | Errores                    |
| `CRITICAL` | Magenta  | Errores críticos           |

---

## 📋 Casos de Uso Comunes

### 1. Depurar "abre claude code"

**Problema:** El comando no funciona

**Solución:**
```bat
# Terminal 1: Visor de logs
ver_logs.bat orchestrator

# Terminal 2: JARVIS
python bin/app.py

# En JARVIS UI, escribe: "abre claude code"
# Observa el log para ver qué intent detecta
```

**Qué buscar en logs:**
- `Detected intent: tool_execution | tool=open_claude_code` ✅ CORRECTO
- `Detected intent: tool_execution | tool=smart_launch` ❌ INCORRECTO (cae en fallback)

---

### 2. Monitorear Voice Daemon

**Uso:**
```bat
# Ver logs de voz en tiempo real
ver_logs.bat daemon
```

**Qué buscar:**
- `Escuchando...` → Esperando comando
- `Comando detectado: X` → Comando reconocido
- `Intent: Y` → Intent detectado
- Errores de micrófono/audio

---

### 3. Debug General

**Uso:**
```bat
# Ver todo en 3 paneles
ver_dashboard.bat
```

**Ventajas:**
- Ves JARVIS, Voice y RAG simultáneamente
- Detectas problemas rápidamente
- Ideal para desarrollo

---

## 🔧 Troubleshooting

### Error: "Archivo de log no encontrado"

**Causa:** JARVIS no está corriendo

**Solución:**
```bat
# Inicia JARVIS primero
cd /path/to/your/project\Proyectos\RAG
python bin\app.py

# Luego abre el visor de logs
ver_logs.bat
```

---

### Los logs no se actualizan

**Causa:** Cache de Python

**Solución:**
```bat
# Limpia cache
limpiar_cache.bat

# Reinicia JARVIS
python bin\app.py
```

---

### Demasiados logs (ruido)

**Solución:** Usa filtros

```bash
# Solo errores
ver_logs.bat error

# Solo un módulo específico
python bin/log_viewer.py --module orchestrator --level INFO
```

---

## 📝 Archivos de Log

| Archivo                  | Contenido                          | Ubicación                            |
|--------------------------|-----------------------------------|--------------------------------------|
| `jarvis.log`             | Logs principales de JARVIS        | `/path/to/your/project\Proyectos\RAG\logs\`   |
| `jarvis_daemon.log`      | Logs del daemon de control por voz| `/path/to/your/project\Proyectos\RAG\logs\`   |
| `rag.log`                | Logs del sistema RAG              | `/path/to/your/project\Proyectos\RAG\logs\`   |

---

## 🎯 Tips Avanzados

### 1. Buscar texto específico en logs

```bash
# Buscar "claude code" en logs
findstr /i "claude code" logs\jarvis.log

# Ver últimas ocurrencias
powershell -NoProfile -Command "Get-Content logs\jarvis.log | Select-String 'claude code' | Select-Object -Last 10"
```

### 2. Logs con timestamps completos

```bash
# Ver logs sin procesar (timestamps completos)
python bin/log_viewer.py --lines 100
```

### 3. Guardar logs filtrados a archivo

```bash
# Guardar solo errores a archivo
python bin/log_viewer.py --level ERROR > errores.txt
```

---

## 🚀 Workflow Recomendado

**Durante Desarrollo:**

1. **Terminal 1:** Dashboard multipanel
   ```bat
   ver_dashboard.bat
   ```

2. **Terminal 2:** JARVIS UI
   ```bat
   python bin\app.py
   ```

3. **Terminal 3:** Comandos específicos
   ```bat
   # Probar funcionalidades
   ```

**Monitoreo Específico:**

```bat
# Solo errores en una ventana aparte
ver_logs.bat error
```

---

## ✅ Resumen

| Herramienta       | Cuándo Usarla                        | Comando                |
|-------------------|--------------------------------------|------------------------|
| `ver_logs.bat`    | Debug rápido, filtro simple          | `ver_logs.bat error`   |
| `log_viewer.py`   | Debug avanzado, múltiples filtros    | `python bin/log_viewer.py --module orchestrator` |
| `ver_dashboard.bat` | Monitoreo general, 3 paneles        | `ver_dashboard.bat`    |

---

**¡Ahora tienes visibilidad completa de lo que hace JARVIS!** 🎉
