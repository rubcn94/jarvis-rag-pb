# Changelog - Reorganización y Fixes (2026-04-30)

## Resumen Ejecutivo

**Problemas resueltos:**
1. ✅ Daemon crasheaba al cerrar ventana → Fixed con watchdog
2. ✅ Autoinicio usaba daemon sin Qt → Fixed, ahora usa watchdog + Qt
3. ✅ Logs en raíz → Movidos a `logs/`
4. ✅ 40+ scripts .bat desorganizados → Reorganizados en carpetas
5. ✅ 412KB de archivos obsoletos → Eliminados

---

## Cambios Realizados

### 1. Estructura de Carpetas

**ANTES:**
```
RAG/
├── 40+ archivos .bat en raíz (confuso)
├── _TO_DELETE/ (412KB basura)
├── jarvis_daemon.log (raíz)
├── START_HERE.md, VOICE_TROUBLESHOOTING.md (raíz)
└── scripts/ (solo contenía faiss_to_qdrant.py)
```

**DESPUÉS:**
```
RAG/
├── scripts/
│   ├── voice/           # 9 scripts control de voz
│   ├── system/          # 5 scripts instalación/diagnóstico
│   └── deprecated/      # 10 scripts viejos (guardados)
├── docs/                # Documentación centralizada
│   ├── INICIO_RAPIDO.md ⭐ (NUEVO)
│   ├── START_HERE.md
│   ├── VOICE_TROUBLESHOOTING.md
│   └── VOICE_DAEMON_GUIDE.md
├── logs/                # Logs centralizados
│   ├── jarvis.log
│   ├── rag.log
│   └── jarvis_daemon.log
└── Solo 3 .bat en raíz (START_AQUI.bat, RESTART_APP.bat, EMPAQUETAR...)
```

---

### 2. Fix Crítico: Autoinicio

**Problema:** `install_autostart.bat` instalaba daemon sin Qt → crash al cerrar ventana.

**Solución:**
```diff
- python jarvis_voice_daemon.py --engine vosk...
+ pythonw jarvis_voice_watchdog.py
```

**Beneficios:**
- ✅ Widget Qt responsive (no se clava)
- ✅ Auto-restart automático si crashea
- ✅ Sin ventana visible (`pythonw`)
- ✅ Logs en `logs/jarvis_daemon.log`
- ✅ Límite 10 reinicios/hora (evita crash loops)

**Archivo modificado:**
- `scripts/voice/install_autostart.bat` (líneas 15, 26-27)

---

### 3. Fix: Ruta de Logs

**Archivos modificados:**
- `jarvis_voice_watchdog.py:29-30` → Log ahora en `logs/jarvis_daemon.log`
- `scripts/voice/start_voice_with_watchdog.bat:22,34` → Referencias actualizadas

---

### 4. Scripts Reorganizados

#### `scripts/voice/` (9 archivos)
```
✅ start_voice_with_watchdog.bat    ⭐ Principal (con auto-restart)
✅ start_voice_qt.bat                  Manual sin watchdog
✅ install_autostart.bat               Configurar autoinicio
✅ uninstall_autostart.bat             Desinstalar autoinicio
✅ emergency_restart_voice.bat         Reinicio de emergencia
   quick_start_voice.bat
   start_voice_daemon.bat
   stop_voice_daemon.bat
   start_voice_silent.bat
```

#### `scripts/system/` (5 archivos)
```
✅ INSTALL_UNIVERSAL.bat            Instalación inicial
✅ VERIFICAR_SISTEMA.bat            Diagnóstico
   install_jarvis.bat
   install_oauth.bat
   setup_and_install.bat
```

#### `scripts/deprecated/` (10 archivos - guardados por si acaso)
```
   JARVIS_START.bat
   START_RAG.bat
   quick_launch.bat
   start_jarvis.bat / start_jarvis_cli.bat / start_jarvis_voice.bat
   JARVIS_GMAIL_SIMPLE.bat / GMAIL_UI_START.bat / QUICK_GMAIL_CLEAN.bat
   TEST_MANUAL_JARVIS.bat
```

---

### 5. Documentación

**Nuevo archivo:**
- `docs/INICIO_RAPIDO.md` - Guía completa de uso con nueva estructura

**Actualizados:**
- `README.md` - Referencias actualizadas a nueva estructura
- `START_AQUI.bat` - Ahora apunta a `docs/INICIO_RAPIDO.md`

---

### 6. Limpieza

**Eliminado:**
- `_TO_DELETE/` (412KB, 26 archivos Python + múltiples .bat obsoletos)
- Cache Python (`__pycache__`, `*.pyc`)

**Movido a `scripts/deprecated/`:**
- 10 scripts .bat duplicados o específicos (Gmail UI, launchers viejos)

---

## Instrucciones de Uso

### Inicio Rápido (Recomendado)

**1. Primera instalación:**
```cmd
scripts\system\INSTALL_UNIVERSAL.bat
```

**2. Iniciar JARVIS manualmente:**
```cmd
scripts\voice\start_voice_with_watchdog.bat
```

**3. Configurar autoinicio (opcional):**
```cmd
scripts\voice\install_autostart.bat
```

**4. Menú interactivo:**
```cmd
START_AQUI.bat
```

---

### Si el Daemon se Clava

```cmd
scripts\voice\emergency_restart_voice.bat
```

**Hace:**
1. Mata procesos Python
2. Limpia `__pycache__`
3. Reinicia con watchdog

---

### Verificar Estado

```cmd
# Ver logs en tiempo real
type logs\jarvis_daemon.log

# PowerShell (tail -f)
Get-Content logs\jarvis_daemon.log -Wait -Tail 50
```

---

## Migración desde Versión Anterior

Si tenías el daemon configurado en autoinicio:

1. **Desinstalar versión vieja:**
   ```cmd
   del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\JARVIS_Voice_Daemon.vbs"
   ```

2. **Reinstalar con versión nueva:**
   ```cmd
   scripts\voice\install_autostart.bat
   ```

3. **Verificar:**
   - Reinicia Windows
   - El widget Qt debería aparecer automáticamente
   - No debe clavarse ni crashear

---

## Checklist de Verificación

- [x] Cache Python limpiado
- [x] Logs centralizados en `logs/`
- [x] Scripts organizados por función
- [x] Autoinicio usa watchdog + Qt
- [x] Documentación actualizada
- [x] Archivos obsoletos eliminados
- [x] README.md actualizado

---

## Próximos Pasos Sugeridos

**Opcional (si quieres mejor calidad de voz):**

1. Descargar modelo completo:
   ```cmd
   python download_vosk_model.py --model vosk-model-es-0.42
   ```

2. Actualizar scripts:
   ```
   Buscar/reemplazar en scripts/voice/*.bat:
   vosk-model-small-es-0.42 → vosk-model-es-0.42
   ```

**Nota:** El modelo `small` funciona perfecto según tus pruebas, esto es solo para precisión extra en palabras complejas.

---

**Fecha:** 2026-04-30
**Tiempo de ejecución:** ~5 minutos
**Archivos modificados:** 6
**Archivos eliminados:** 26+
**Carpetas eliminadas:** 1 (`_TO_DELETE/`)
**Espacio liberado:** 412KB
