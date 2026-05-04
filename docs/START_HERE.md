# JARVIS Voice - Quick Start

## 🚀 Cómo iniciar JARVIS (RECOMENDADO)

### Opción 1: Qt integrada con auto-restart (más robusto)
```bash
start_voice_with_watchdog.bat
```
✅ Widget responsive
✅ Auto-restart si crashea
✅ Logs en `jarvis_daemon.log`

### Opción 2: Qt integrada sin watchdog (más simple)
```bash
start_voice_qt.bat
```
✅ Widget responsive
❌ Sin auto-restart

### Opción 3: Reinicio de emergencia
```bash
emergency_restart_voice.bat
```
Mata procesos + limpia cache + reinicia con watchdog

---

## ❌ NO usar (widget se clava)

```bash
# NO USAR - versión antigua con widget clavado
start_voice_daemon.bat
python jarvis_voice_daemon.py
```

---

## 📋 Resumen de versiones

| Archivo | Widget responsive | Auto-restart | Recomendado |
|---------|------------------|--------------|-------------|
| `jarvis_voice_daemon_qt.py` | ✅ SÍ | ❌ NO | ⭐ SÍ |
| `jarvis_voice_daemon.py` | ❌ NO (se clava) | ❌ NO | ❌ NO |
| `jarvis_voice_watchdog.py` | ✅ SÍ (usa Qt) | ✅ SÍ | ⭐⭐ MEJOR |

---

## 🔧 Troubleshooting

Si algo falla, lee: **`VOICE_TROUBLESHOOTING.md`**

Problemas comunes:
- Widget clavado → Usar versión Qt (`start_voice_qt.bat`)
- Daemon no responde → `emergency_restart_voice.bat`
- No detecta "jarvis" → Verificar micrófono con `test_microphone.py`

---

## 🎯 Modo de uso

1. Inicia con `start_voice_with_watchdog.bat`
2. Espera a que aparezca el orb verde (LISTENING)
3. Di "**jarvis** + comando"
   - Ejemplo: "jarvis abre youtube"
   - Ejemplo: "jarvis busca en google python tutorial"
4. Para detener: Ctrl+C o crea archivo `.jarvis_stop`

---

## 📝 Logs y debugging

- **Logs del watchdog:** `jarvis_daemon.log`
- **Ver últimas 50 líneas:** `tail -n 50 jarvis_daemon.log`
- **Buscar errores:** `grep ERROR jarvis_daemon.log`
