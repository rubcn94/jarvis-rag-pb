# Inicio Rápido - JARVIS Voice Daemon

## Estructura Reorganizada

```
RAG/
├── scripts/
│   ├── voice/              # Scripts de control de voz
│   └── system/             # Scripts de instalación/diagnóstico
├── docs/                   # Documentación
├── logs/                   # Logs del daemon
│   └── jarvis_daemon.log
├── models/                 # Modelos de voz
└── jarvis/                 # Código Python
```

---

## Uso Rápido

### 1. Iniciar JARVIS manualmente (CON auto-restart)

```cmd
scripts\voice\start_voice_with_watchdog.bat
```

**Características:**
- ✅ Widget Qt responsive (no se clava)
- ✅ Auto-restart si se cierra inesperadamente
- ✅ Logs en `logs\jarvis_daemon.log`
- ✅ Límite 10 reinicios/hora (evita loops)

**Para detener:** `Ctrl+C` o crear archivo `.jarvis_stop`

---

### 2. Configurar autoinicio en Windows

```cmd
scripts\voice\install_autostart.bat
```

Crea un VBS script en:
```
%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\JARVIS_Voice_Daemon.vbs
```

**Importante:** Usa `watchdog` → auto-restart automático tras crashes.

**Desinstalar autoinicio:**
```cmd
scripts\voice\uninstall_autostart.bat
```

---

### 3. Reinicio de emergencia (si se clava)

```cmd
scripts\voice\emergency_restart_voice.bat
```

**Hace:**
1. Mata todos los procesos Python
2. Limpia cache `__pycache__`
3. Reinicia daemon con watchdog

---

## Configuración del Modelo de Voz

**Modelo actual:** `vosk-model-small-es-0.42` (50MB, funciona perfecto)

Si quieres modelo completo (~1.5GB, mejor precisión):

1. Descargar:
   ```cmd
   python download_vosk_model.py --model vosk-model-es-0.42
   ```

2. Actualizar scripts (cambiar en todos los `.bat`):
   ```
   models/vosk-model-small-es-0.42  →  models/vosk-model-es-0.42
   ```

---

## Resolución de Problemas

### Daemon se cierra solo

**Causa:** Cerraste la ventana de consola → mata el proceso

**Solución:** Usa `start_voice_with_watchdog.bat` en lugar de versiones sin watchdog

### Widget se clava ("No responde")

**Causa:** Usas versión antigua sin integración Qt

**Solución:** Watchdog ya usa `jarvis_voice_daemon_qt.py` (versión correcta)

### Ver logs en tiempo real

```cmd
type logs\jarvis_daemon.log
```

O con PowerShell:
```powershell
Get-Content logs\jarvis_daemon.log -Wait -Tail 50
```

---

## Instalación Inicial

Si es primera vez:

```cmd
scripts\system\INSTALL_UNIVERSAL.bat
```

Instala:
- Dependencias Python
- Modelos de voz
- Configuración inicial

---

## Verificar Instalación

```cmd
scripts\system\VERIFICAR_SISTEMA.bat
```

Chequea:
- Python instalado
- Dependencias (`PyQt6`, `faster-whisper`, `vosk`, etc.)
- Modelos descargados
- Configuración `.env`

---

## Comandos de Voz

Una vez iniciado, di:

```
"Jarvis, abre Chrome"
"Jarvis, busca en Google Python tutorials"
"Jarvis, abre Spotify y pon música"
```

**Múltiples comandos:**
```
"Jarvis, abre Chrome y busca en Google noticias"
```
(Usa " y " como separador)

---

## Notas Importantes

1. **Modelo funciona perfecto:** El `small` va bien, no es necesario cambiarlo salvo que necesites más precisión en palabras complejas.

2. **Autoinicio fixed:** Ahora usa watchdog → si crashea, se reinicia solo.

3. **Logs centralizados:** Todo en `logs/jarvis_daemon.log`.

4. **Limpieza hecha:** Eliminados 412KB de archivos obsoletos (`_TO_DELETE/`).

---

**Última actualización:** 2026-04-30
