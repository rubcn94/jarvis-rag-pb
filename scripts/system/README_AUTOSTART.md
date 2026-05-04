# JARVIS Auto-Start Configuration

Scripts para configurar JARVIS Voice para que se inicie automáticamente al arrancar Windows.

## 🎯 ¿Qué hace el auto-start?

Cuando configures el auto-start, JARVIS Voice se ejecutará automáticamente:
- ✅ Al iniciar sesión en Windows
- ✅ En segundo plano (modo daemon)
- ✅ Escuchando continuamente la palabra "jarvis"
- ✅ Con auto-restart si se crashea

## 📋 Opciones disponibles

### **Opción 1: Carpeta de inicio** (Recomendada para uso personal)

**Ventajas:**
- ✅ Fácil de configurar (no requiere permisos admin)
- ✅ Fácil de desactivar (solo eliminar el acceso directo)
- ✅ Se ejecuta cuando inicias sesión

**Desventajas:**
- ❌ No se ejecuta si cierras sesión

**Cómo configurar:**
```bash
# Añadir a inicio
scripts\system\add_to_startup.bat

# Remover de inicio
scripts\system\remove_from_startup.bat
```

**Ubicación del acceso directo:**
```
%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\JARVIS Voice.lnk
```

---

### **Opción 2: Tarea programada** (Para uso avanzado)

**Ventajas:**
- ✅ Más fiable (se ejecuta incluso si cambias de usuario)
- ✅ Más control (puedes configurar retrasos, condiciones, etc.)
- ✅ Se puede ejecutar con privilegios elevados

**Desventajas:**
- ❌ Requiere permisos de administrador para crear la tarea
- ❌ Más complejo de gestionar

**Cómo configurar:**
```bash
# Crear tarea (ejecutar como Administrador)
scripts\system\create_scheduled_task.bat

# Remover tarea
scripts\system\remove_scheduled_task.bat
```

**Gestionar la tarea:**
1. Presiona `Win + R`
2. Escribe `taskschd.msc`
3. Busca "JARVIS Voice Assistant"

---

## 🔧 Gestión manual

### Ver si JARVIS está corriendo:
```bash
# PowerShell
Get-Process python* | Select-Object Id,ProcessName,StartTime
```

### Detener JARVIS manualmente:
```bash
# Crear archivo .jarvis_stop
echo. > .jarvis_stop

# O matar todos los procesos Python
powershell -Command "Stop-Process -Name python -Force"
```

### Iniciar JARVIS manualmente:
```bash
JARVIS_VOICE.bat
```

---

## 🐛 Troubleshooting

### El daemon no se inicia automáticamente

**Verifica:**
1. ¿Existe el acceso directo en Startup?
   ```bash
   dir "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup" | findstr JARVIS
   ```

2. ¿La tarea programada existe?
   ```bash
   schtasks /Query /TN "JARVIS Voice Assistant"
   ```

### El daemon se crashea al iniciar

**Revisa los logs:**
```bash
# Ver últimas líneas del log
type logs\jarvis_daemon.log | more
```

**Posibles causas:**
- Modelo Vosk no encontrado → Ejecuta `python tools/download_vosk_model.py`
- Micrófono no disponible → Verifica que el micrófono esté conectado
- Puerto de audio ocupado → Reinicia el sistema

### Múltiples instancias corriendo

**Solución:**
```bash
scripts\system\kill_jarvis_instances.bat
```

---

## ⚙️ Configuración avanzada

### Cambiar modelo de wake word

Edita `bin\jarvis_voice_watchdog.py` línea 121:
```python
"--model-path", "models/vosk-model-small-es-0.42",  # Cambiar aquí
```

### Cambiar modelo STT (transcripción)

Edita `bin\jarvis_voice_watchdog.py` línea 123:
```python
"--stt-model", "base",  # Opciones: tiny, base, small, medium, large-v3-turbo
```

### Deshabilitar TTS (voz de respuesta)

Edita `JARVIS_VOICE.bat` y añade `--no-tts` al comando.

---

## 📝 Notas

- El watchdog reiniciará automáticamente el daemon si se crashea (máx 10 veces/hora)
- Los logs se guardan en `logs/jarvis_daemon.log`
- Para detener permanentemente, crea el archivo `.jarvis_stop` en la raíz del proyecto

---

**Última actualización:** 2026-04-30
