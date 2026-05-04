# JARVIS Voice - Troubleshooting Guide

## Problema: Daemon se clava y no responde a "jarvis"

### Síntomas
- El proceso Python está corriendo pero no responde
- Widget visible pero sin cambiar de color (frozen/not responding)
- No hay respuesta al decir "jarvis"

### Causas comunes
1. **Excepción no capturada** - El bucle de wake word se rompió
2. **Widget Qt sin event loop** - PyQt6 event loop no está corriendo (WIDGET CLAVADO)
3. **Micrófono bloqueado** - Otra app usa el micrófono
4. **Modelo Vosk corrupto** - Archivos del modelo dañados

### ⚠️ SOLUCIÓN DEFINITIVA: Usar versión Qt integrada

**Problema con versión antigua (`jarvis_voice_daemon.py`):**
- Wake word detector corre en modo blocking
- Widget PyQt6 se crea pero event loop nunca arranca
- Widget queda "not responding" (clavado)

**Solución: Usar `jarvis_voice_daemon_qt.py`**
- Wake word detector en thread separado
- Qt event loop corre en thread principal
- Widget siempre responsive
- Auto-restart con watchdog

### Soluciones

#### 1. Usar versión Qt integrada (RECOMENDADO)
```bash
# Opción A: Directamente (sin watchdog)
start_voice_qt.bat

# Opción B: Con watchdog auto-restart
start_voice_with_watchdog.bat  (ya actualizado para usar versión Qt)
```

Ventajas:
- ✅ Widget siempre responsive
- ✅ Wake word en background thread
- ✅ Event loop Qt corriendo correctamente
- ✅ Compatible con watchdog

#### 2. Reinicio rápido de emergencia
```bash
# Windows
emergency_restart_voice.bat
```

Esto hace:
- ✅ Mata todos los procesos Python
- ✅ Limpia cache `__pycache__`
- ✅ Reinicia con watchdog auto-restart (versión Qt)

#### 2. Reinicio manual
```bash
# Matar procesos
taskkill /F /IM python.exe /T

# Limpiar cache
for /d /r . %d in (__pycache__) do @if exist "%d" rd /s /q "%d"

# Iniciar con watchdog
python jarvis_voice_watchdog.py
```

#### 3. Verificar logs
Los logs se guardan automáticamente en `jarvis_daemon.log`:

```bash
# Ver últimas líneas
tail -n 50 jarvis_daemon.log

# Buscar errores
grep ERROR jarvis_daemon.log
grep EXCEPTION jarvis_daemon.log
```

#### 4. Test diagnóstico

##### Probar micrófono
```bash
python test_microphone.py
```

##### Probar Vosk modelo
```bash
python -c "from vosk import Model; Model('models/vosk-model-small-es-0.42')"
```

##### Probar widget
```bash
python jarvis/voice/status_widget_qt.py
```

---

## Uso recomendado: Versión Qt con watchdog

### Opción 1: Qt integrada SIN watchdog (más simple)
```bash
start_voice_qt.bat
# o
python jarvis_voice_daemon_qt.py --model-path models/vosk-model-small-es-0.42
```

### Opción 2: Qt integrada CON watchdog (más robusto)
```bash
start_voice_with_watchdog.bat
# o
python jarvis_voice_watchdog.py
```

### Opción 3: Versión antigua (NO RECOMENDADO - widget se clava)
```bash
python jarvis_voice_daemon.py --engine vosk --model-path models/vosk-model-small-es-0.42
```

### Características del watchdog
- ✅ **Auto-restart** si el daemon crashea
- ✅ **Rate limiting** - Máximo 10 reinicios/hora (evita crash loops)
- ✅ **Logging a archivo** - Todo guardado en `jarvis_daemon.log`
- ✅ **Graceful shutdown** - Ctrl+C o archivo `.jarvis_stop`

### Detener watchdog
```bash
# Opción 1: Ctrl+C en la terminal

# Opción 2: Crear archivo stop
echo. > .jarvis_stop
```

---

## Problemas conocidos y soluciones

### 1. Widget desaparece al hacer doble click
**Causa:** Comportamiento intencional (hide en vez de destroy)

**Solución:** El widget se re-mostrará automáticamente al detectar wake word

### 2. Daemon no detecta wake word
**Diagnóstico:**
```bash
# Ver si está recibiendo audio
grep "Recognized:" jarvis_daemon.log

# Ver último texto reconocido
grep "Partial:" jarvis_daemon.log
```

**Soluciones:**
- Hablar más alto
- Acercarse al micrófono
- Verificar que el micrófono correcto está seleccionado

### 3. "program aborting due to window-CLOSE event"
**Causa:** PyQt6 detecta que stdout/stderr está siendo redirigido

**Solución:** Ya corregido en watchdog v2 - el daemon ahora imprime directamente a consola

### 5. "Too many restarts" error
**Causa:** Más de 10 crashes en 1 hora

**Solución:**
1. Revisar logs: `jarvis_daemon.log`
2. Identificar causa raíz del crash
3. Fixear problema
4. Esperar 1 hora o ajustar límite en `jarvis_voice_watchdog.py`

### 6. PyQt6 no disponible
```bash
pip install PyQt6
```

### 7. Vosk modelo no encontrado
```bash
# Descargar modelo
python download_vosk_model.py

# O manualmente desde:
# https://alphacephei.com/vosk/models
# Extraer a: models/vosk-model-small-es-0.42/
```

---

## Arquitectura del sistema

### Componentes

**Versión Qt integrada (RECOMENDADA):**
```
jarvis_voice_watchdog.py  (supervisión - opcional)
    └─> jarvis_voice_daemon_qt.py  (daemon Qt integrado)
            ├─> WakeWordThread (QThread)  (wake word en background)
            ├─> stt.py  (transcripción)
            ├─> orchestrator.py  (procesamiento)
            ├─> tts.py  (síntesis voz)
            └─> status_widget_qt.py  (widget visual - responsive)
```

**Versión antigua (widget se clava):**
```
jarvis_voice_daemon.py  (daemon blocking)
    ├─> wake_word_sounddevice.py  (blocking loop - problema!)
    └─> status_widget_qt.py  (sin event loop - se clava!)
```

### Flujo normal (versión Qt integrada)
1. **Daemon Qt** inicia
2. **Qt event loop** arranca en thread principal
3. **Wake word thread** arranca en background
4. **Widget** es responsive (event loop procesando eventos)
5. Al detectar "jarvis":
   - Signal → `_on_wake_word()` (en main thread)
   - Widget cambia a azul (WAKE_DETECTED)
   - STT transcribe comando
   - Orchestrator ejecuta
   - TTS habla respuesta
   - Vuelve a LISTENING (verde)
6. Si daemon crashea → Watchdog lo reinicia (si está habilitado)

### Flujo de error (SIN watchdog)
1. Daemon crashea
2. ❌ No hay reinicio
3. ❌ Usuario debe reiniciar manualmente

### Flujo de error (CON watchdog)
1. Daemon crashea
2. ✅ Watchdog detecta salida
3. ✅ Espera 5 segundos
4. ✅ Reinicia automáticamente
5. ✅ Todo registrado en `jarvis_daemon.log`

---

## Mejores prácticas

### ✅ Usar versión Qt integrada
```bash
# Mejor: Qt + watchdog
start_voice_with_watchdog.bat

# Bien: Solo Qt (sin auto-restart)
start_voice_qt.bat

# MAL: Versión antigua (widget se clava)
start_voice_daemon.bat
```

### ✅ Revisar logs después de crashes
```bash
tail -n 100 jarvis_daemon.log
```

### ✅ Limpiar cache después de cambios en código
```bash
# Incluido en emergency_restart_voice.bat
for /d /r . %d in (__pycache__) do @if exist "%d" rd /s /q "%d"
```

### ✅ Test incremental después de cambios
```bash
# 1. Test micrófono
python test_microphone.py

# 2. Test widget solo
python jarvis/voice/status_widget_qt.py

# 3. Test daemon completo (versión Qt)
python jarvis_voice_daemon_qt.py --model-path models/vosk-model-small-es-0.42
```

---

## Referencias

- **Vosk models:** https://alphacephei.com/vosk/models
- **PyQt6 docs:** https://www.riverbankcomputing.com/static/Docs/PyQt6/
- **Documentación completa:** `docs/VOICE_DAEMON_GUIDE.md`
