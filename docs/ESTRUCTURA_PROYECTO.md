# Estructura del Proyecto RAG

## Vista General

```
RAG/
├── START_AQUI.bat              ⭐ ÚNICO LAUNCHER - Menú interactivo principal
├── README.md                   📖 Documentación principal
├── RAG_icon.ico               🎨 Icono del proyecto
│
├── bin/                        🚀 Ejecutables principales
│   ├── app_desktop_full.py         GUI Desktop completa
│   ├── jarvis_cli.py               CLI interactiva
│   ├── jarvis_voice_daemon_qt.py   Daemon de voz (Qt)
│   ├── jarvis_voice_watchdog.py    Watchdog auto-restart
│   └── ui_*.py                     Módulos UI auxiliares
│
├── scripts/                    📜 Scripts de control
│   ├── voice/                      Control de voz
│   │   ├── start_voice_with_watchdog.bat    ⭐ Inicio con auto-restart
│   │   ├── install_autostart.bat            Configurar autoinicio
│   │   └── emergency_restart_voice.bat      Reinicio de emergencia
│   ├── system/                     Instalación/diagnóstico
│   │   ├── INSTALL_UNIVERSAL.bat
│   │   └── VERIFICAR_SISTEMA.bat
│   └── deprecated/                 Scripts antiguos (respaldo)
│
├── config/                     ⚙️ Configuración
│   ├── requirements*.txt           Dependencias Python
│   ├── pyproject.toml              Configuración del proyecto
│   └── oauth/                      Credenciales OAuth
│       ├── gmail_credentials/
│       ├── gmail_tokens/
│       └── gdrive_*
│
├── tools/                      🔧 Herramientas auxiliares
│   ├── setup_oauth.py              Configurar OAuth
│   ├── download_vosk_model.py      Descargar modelos de voz
│   ├── verify_install.py           Verificar instalación
│   ├── gmail_cleaner_ui.py         Limpiador de Gmail
│   └── deprecated/                 Versiones antiguas
│
├── docs/                       📚 Documentación
│   ├── INICIO_RAPIDO.md            ⭐ Guía de uso rápido
│   ├── ESTRUCTURA_PROYECTO.md      Este archivo
│   ├── VOICE_DAEMON_GUIDE.md       Control por voz
│   ├── VOICE_TROUBLESHOOTING.md    Resolución problemas voz
│   ├── OAUTH_SETUP.md              Configuración OAuth
│   └── guides/                     Guías específicas
│
├── logs/                       📋 Logs del sistema
│   ├── jarvis.log
│   ├── rag.log
│   └── jarvis_daemon.log
│
├── tests/                      🧪 Tests
│   ├── manual/                     Tests manuales
│   │   ├── test_voice_timing.py
│   │   └── test_microphone.py
│   └── test_*.py                   Tests automatizados
│
├── models/                     🤖 Modelos AI
│   └── vosk-model-small-es-0.42/   Modelo de voz español
│
├── jarvis/                     🧠 Código core del sistema
│   ├── orchestrator.py
│   ├── tools/
│   ├── voice/
│   └── rag/
│
├── api/                        🌐 API REST
├── data/                       💾 Datos del sistema
├── vectorstore/                🔍 Base de datos vectorial
├── ingestion/                  📥 Pipeline de ingestión
├── retrieval/                  🔎 Sistema de búsqueda
├── llm/                        🤖 Proveedores LLM
├── utils/                      🛠️ Utilidades
├── examples/                   📝 Ejemplos de uso
├── cache/                      ⚡ Cache temporal
└── rasa/                       💬 Chatbot (opcional)
```

---

## Carpetas Principales

### `bin/` - Ejecutables

**Propósito:** Todos los scripts Python ejecutables principales.

**Contenido:**
- `app_desktop_full.py` - GUI Desktop completa
- `jarvis_cli.py` - CLI interactiva
- `jarvis_voice_daemon_qt.py` - Daemon de voz con Qt
- `jarvis_voice_watchdog.py` - Watchdog con auto-restart
- `ui_*.py` - Módulos de interfaz gráfica

**Uso:**
```cmd
# Desde raíz del proyecto
python bin\app_desktop_full.py
python bin\jarvis_cli.py
python bin\jarvis_voice_watchdog.py
```

---

### `scripts/` - Scripts de Control

**Propósito:** Scripts batch (.bat) para control del sistema.

#### `scripts/voice/`
Scripts de control de voz:
- `start_voice_with_watchdog.bat` - ⭐ Inicio recomendado (auto-restart)
- `install_autostart.bat` - Configurar autoinicio en Windows
- `uninstall_autostart.bat` - Desinstalar autoinicio
- `emergency_restart_voice.bat` - Reinicio de emergencia

#### `scripts/system/`
Scripts de sistema:
- `INSTALL_UNIVERSAL.bat` - Instalación inicial completa
- `VERIFICAR_SISTEMA.bat` - Verificar dependencias
- `RESTART_APP.bat` - Reiniciar aplicación
- `EMPAQUETAR_PARA_DISTRIBUCION.bat` - Crear distribución

#### `scripts/deprecated/`
Scripts antiguos guardados por compatibilidad.

---

### `config/` - Configuración

**Propósito:** Archivos de configuración y credenciales.

**Contenido:**
- `requirements.txt` - Dependencias principales
- `requirements_voice_addon.txt` - Dependencias de voz
- `pyproject.toml` - Configuración del proyecto
- `oauth/` - Credenciales OAuth (Gmail, Drive)

**Nota:** `config/oauth/` contiene credenciales sensibles → NO commitear a Git.

---

### `tools/` - Herramientas

**Propósito:** Scripts auxiliares y herramientas de configuración.

**Contenido:**
- `setup_oauth.py` - Configurar OAuth interactivo
- `download_vosk_model.py` - Descargar modelos de voz
- `verify_install.py` - Verificar instalación
- `gmail_cleaner_ui.py` - Limpiador de Gmail
- `Dockerfile`, `docker-compose.yml` - Docker
- `deprecated/` - Versiones antiguas de daemons

---

### `docs/` - Documentación

**Propósito:** Documentación completa del proyecto.

**Archivos clave:**
- `INICIO_RAPIDO.md` - ⭐ Empieza aquí
- `ESTRUCTURA_PROYECTO.md` - Este archivo
- `VOICE_DAEMON_GUIDE.md` - Guía de voz completa
- `VOICE_TROUBLESHOOTING.md` - Resolución de problemas
- `OAUTH_SETUP.md` - Configuración OAuth detallada
- `guides/` - Guías específicas de funcionalidades

---

### `logs/` - Logs

**Propósito:** Logs centralizados del sistema.

**Archivos:**
- `jarvis.log` - Log principal de JARVIS
- `rag.log` - Log del pipeline RAG
- `jarvis_daemon.log` - Log del daemon de voz

**Rotación:** Los logs rotan automáticamente cada 10MB.

---

### `tests/` - Tests

**Propósito:** Tests del sistema.

#### `tests/manual/`
Tests manuales (ejecutar según necesites):
- `test_voice_timing.py` - Test de latencia de voz
- `test_microphone.py` - Test de micrófono
- `test_drive_download.py` - Test de Google Drive

#### `tests/`
Tests automatizados (unittest/pytest).

---

### `jarvis/` - Core del Sistema

**Propósito:** Código Python principal de JARVIS.

**Estructura:**
```
jarvis/
├── orchestrator.py     # Orquestador principal
├── config.py           # Configuración
├── tools/              # Herramientas (25+)
├── voice/              # Sistema de voz
│   ├── stt.py              STT (Whisper)
│   ├── tts.py              TTS
│   └── wake_word*.py       Wake word detection
└── rag/                # Pipeline RAG
```

---

## Archivos en Raíz

**Solo 3 archivos permitidos en raíz:**

1. **`START_AQUI.bat`** - ⭐ Launcher principal (menú interactivo)
2. **`README.md`** - Documentación principal del proyecto
3. **`RAG_icon.ico`** - Icono del proyecto

**Carpetas en raíz:** Solo carpetas organizadas (ver estructura arriba).

---

## Flujo de Trabajo Típico

### Primera instalación

```cmd
# 1. Instalar dependencias
scripts\system\INSTALL_UNIVERSAL.bat

# 2. Verificar instalación
python tools\verify_install.py

# 3. Configurar OAuth (si usas Gmail/Drive)
python tools\setup_oauth.py

# 4. Iniciar aplicación
START_AQUI.bat → Opción 1 (GUI Desktop)
```

---

### Uso diario

**Opción A: GUI Desktop**
```cmd
START_AQUI.bat → Opción 1
```

**Opción B: CLI**
```cmd
START_AQUI.bat → Opción 2
```

**Opción C: Control por voz**
```cmd
scripts\voice\start_voice_with_watchdog.bat
# Di "Jarvis" para activar
```

---

### Configurar autoinicio (opcional)

```cmd
# Instalar
scripts\voice\install_autostart.bat

# Desinstalar
scripts\voice\uninstall_autostart.bat
```

Se iniciará automáticamente al hacer login en Windows.

---

## Mantenimiento

### Ver logs

```cmd
# Última ejecución
type logs\jarvis_daemon.log

# Tiempo real (PowerShell)
Get-Content logs\jarvis_daemon.log -Wait -Tail 50
```

### Limpiar cache

```cmd
# Manual
rd /s /q __pycache__
del /s *.pyc

# Automático (ya incluido en emergency_restart)
scripts\voice\emergency_restart_voice.bat
```

### Actualizar dependencias

```cmd
pip install -r config\requirements.txt --upgrade
```

---

## Migración desde Versión Antigua

Si tienes versión anterior con archivos desorganizados:

1. **Backup actual:**
   ```cmd
   xcopy /path/to/your/project\Proyectos\RAG /path/to/your/project\Proyectos\RAG_backup /E /I
   ```

2. **Pull nueva estructura:**
   ```cmd
   git pull origin main
   ```

3. **Reinstalar autoinicio (si lo tenías):**
   ```cmd
   scripts\voice\uninstall_autostart.bat
   scripts\voice\install_autostart.bat
   ```

4. **Verificar rutas:**
   ```cmd
   python tools\verify_install.py
   ```

---

## Reglas de Organización

**✅ HACER:**
- Nuevos ejecutables → `bin/`
- Nuevos scripts .bat → `scripts/voice/` o `scripts/system/`
- Nueva documentación → `docs/`
- Nuevos tests → `tests/` o `tests/manual/`
- Herramientas auxiliares → `tools/`

**❌ NO HACER:**
- Archivos .py en raíz (excepto casos muy específicos coordinados)
- Archivos .bat en raíz (solo `START_AQUI.bat`)
- Archivos .md en raíz (excepto `README.md`)
- Credenciales en raíz

**Carpetas en raíz:** Solo carpetas organizadas, nunca archivos sueltos.

---

**Última actualización:** 2026-04-30 (reorganización completa)
