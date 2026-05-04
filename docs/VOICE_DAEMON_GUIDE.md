# JARVIS Voice Daemon - Guía de Uso

Control de voz en segundo plano con activación por palabra clave.

---

## 🎯 Características

- ✅ **Wake Word Detection** - Di "Jarvis" para activar
- ✅ **Background Service** - Escucha continua sin bloquear el PC
- ✅ **Offline STT** - faster-whisper (4× más rápido que Whisper)
- ✅ **TTS Opcional** - Respuestas por voz
- ✅ **25+ Herramientas** - Todo lo que hace JARVIS CLI, por voz

---

## 🚀 Instalación Rápida

### 1. Instalar dependencias

```bash
pip install -r requirements.txt
```

**Dependencias nuevas:**
- `pvporcupine` - Wake word engine (recomendado)
- `pyaudio` - Audio I/O
- `faster-whisper` - STT rápido
- `vosk` - Wake word alternativo (opcional)

### 2. Configurar Wake Word Engine

#### Opción A: **Porcupine** (recomendado)

**Ventajas:**
- ✅ Muy bajo consumo CPU (~1-2%)
- ✅ Offline después de descargar modelo
- ✅ Wake words integradas: "jarvis", "computer", "alexa", "hey google", etc.
- ✅ Calidad profesional (lo usa Alexa)

**Desventajas:**
- ❌ Requiere registro gratis

**Pasos:**

1. Ir a: https://console.picovoice.ai/
2. Crear cuenta (gratis)
3. Crear un **AccessKey**
4. Copiar clave

**Configurar:**

```bash
# Añadir a .env
PORCUPINE_ACCESS_KEY=your-access-key-here
JARVIS_WAKE_WORD=jarvis
JARVIS_VOICE_ENGINE=porcupine
```

#### Opción B: **Vosk** (100% offline, sin registro)

**Ventajas:**
- ✅ 100% offline
- ✅ Sin registro
- ✅ Personalizable

**Desventajas:**
- ❌ Mayor consumo CPU (~5-10%)
- ❌ Requiere descargar modelo (~40MB)

**Pasos:**

1. Descargar modelo Vosk:
   - Español: https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip
   - Inglés: https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip

2. Extraer en: `models/vosk-model-small-es-0.42/`

**Configurar:**

```bash
# Añadir a .env
JARVIS_WAKE_WORD=jarvis
JARVIS_VOICE_ENGINE=vosk
```

---

## ▶️ Uso

### Método 1: Launcher Interactivo (Windows)

```bash
# Doble click en:
start_voice_daemon.bat
```

**Opciones:**
1. **Interactive setup** - Wizard paso a paso (primera vez)
2. **Quick start** - Usa config guardada en `.env`
3. **Background mode** - Ejecuta minimizado

### Método 2: Línea de comandos

```bash
# Con Porcupine (recomendado)
python jarvis_voice_daemon.py --engine porcupine --access-key YOUR_KEY

# Con Vosk (offline)
python jarvis_voice_daemon.py --engine vosk --model-path models/vosk-model-small-es-0.42

# Interactive setup
python jarvis_voice_daemon.py --interactive

# Con config en .env
python jarvis_voice_daemon.py
```

### Método 3: En segundo plano (background)

```bash
# Windows - Ejecutar minimizado
start /B /MIN python jarvis_voice_daemon.py

# Linux/Mac - Con nohup
nohup python jarvis_voice_daemon.py &
```

---

## 🎤 Flujo de Uso

1. **Iniciar daemon** → Escucha continua de "Jarvis"
2. **Di "Jarvis"** → Despierta y emite beep/voz
3. **Di tu comando** → Graba 5 segundos
4. **Transcribe y ejecuta** → faster-whisper + orchestrator
5. **Responde** → TTS o texto en consola
6. **Vuelve a dormir** → Espera siguiente "Jarvis"

---

## 📋 Ejemplos de Comandos

```
Usuario: "Jarvis"
JARVIS: [beep] / "Sí?"

Usuario: "Abre Brave"
JARVIS: [abre navegador] "Brave abierto"

Usuario: "Jarvis"
JARVIS: "Sí?"

Usuario: "Busca archivos de configuración"
JARVIS: "Encontré 15 archivos .config en C:/Users/..."

Usuario: "Jarvis"
JARVIS: "Sí?"

Usuario: "Git status"
JARVIS: "On branch main, nothing to commit, working tree clean"
```

---

## 🛑 Detener Daemon

### Método 1: Stop script (Windows)

```bash
# Doble click en:
stop_voice_daemon.bat
```

### Método 2: Archivo stop

```bash
# Crear archivo en raíz del proyecto
echo stop > .jarvis_stop
```

Daemon detecta el archivo y se apaga automáticamente.

### Método 3: Ctrl+C

Si está corriendo en foreground, simplemente `Ctrl+C`.

### Método 4: Matar proceso (último recurso)

```bash
# Windows
taskkill /F /IM python.exe /FI "WINDOWTITLE eq *jarvis*"

# Linux/Mac
pkill -f jarvis_voice_daemon
```

---

## ⚙️ Configuración Avanzada

### Variables de entorno (`.env`)

```bash
# Wake Word
PORCUPINE_ACCESS_KEY=your-key-here
JARVIS_WAKE_WORD=jarvis
JARVIS_VOICE_ENGINE=porcupine

# STT Model (tiny/base/small/medium/large-v3-turbo)
JARVIS_STT_MODEL=base

# TTS (optional)
ELEVENLABS_API_KEY=...
```

### Cambiar palabra clave

**Porcupine - Wake words integradas:**
- `jarvis`
- `computer`
- `alexa`
- `hey google`
- `hey siri`
- `ok google`
- `porcupine`
- `terminator`
- `americano`
- `blueberry`
- `bumblebee`
- `grapefruit`
- `grasshopper`
- `picovoice`

**Cambiar:**

```bash
# En .env
JARVIS_WAKE_WORD=computer
```

**Vosk - Custom:**

Vosk acepta cualquier palabra en el vocabulario del modelo (español/inglés).

```bash
JARVIS_WAKE_WORD=asistente
```

### Ajustar sensibilidad

```python
# En jarvis_voice_daemon.py
daemon = JarvisVoiceDaemon(
    wake_engine="porcupine",
    sensitivity=0.7,  # 0.0 (menos sensible) - 1.0 (más sensible)
)
```

- **0.3-0.4** - Menos false positives, más difícil activar
- **0.5** - Equilibrado (default)
- **0.7-0.8** - Más sensible, más false positives

### Cambiar duración de grabación

```python
# En jarvis_voice_daemon.py, método _on_wake_word()
audio_file = self._record_audio(duration=5)  # Cambiar a 3, 7, 10, etc.
```

---

## 🐛 Troubleshooting

### Error: `pyaudio not available`

**Windows:**

```bash
# Opción 1: Wheel precompilado
pip install pipwin
pipwin install pyaudio

# Opción 2: Unofficial binary
pip install pyaudio-binary
```

**Linux:**

```bash
sudo apt install portaudio19-dev python3-pyaudio
pip install pyaudio
```

**Mac:**

```bash
brew install portaudio
pip install pyaudio
```

### Error: `Porcupine requires access_key`

1. Ir a: https://console.picovoice.ai/
2. Sign up (gratis)
3. Crear AccessKey
4. Copiar en `.env`:

```bash
PORCUPINE_ACCESS_KEY=your-key-here
```

### Error: `Vosk model not found`

1. Descargar modelo: https://alphacephei.com/vosk/models
2. Extraer en `models/vosk-model-small-es-0.42/`
3. Verificar estructura:

```
models/
└── vosk-model-small-es-0.42/
    ├── am/
    ├── conf/
    ├── graph/
    └── ivector/
```

### Error: `faster-whisper not available`

```bash
pip install faster-whisper
```

**Nota:** Requiere `ffmpeg` instalado en sistema.

**Windows:**

```bash
# Descargar desde: https://ffmpeg.org/download.html
# O con chocolatey:
choco install ffmpeg
```

**Linux:**

```bash
sudo apt install ffmpeg
```

### Wake word no detecta bien

**Soluciones:**

1. **Aumentar sensibilidad** (ver Configuración Avanzada)
2. **Mejorar micrófono** - Revisar niveles en Windows Sound Settings
3. **Reducir ruido ambiente**
4. **Cambiar wake word** - Algunas palabras se detectan mejor
5. **Probar Vosk** si Porcupine falla

### Daemon consume mucha CPU

**Normal:**
- Porcupine: 1-3% CPU en idle
- Vosk: 5-10% CPU en idle
- Durante transcripción (faster-whisper): 20-50% CPU por 1-2s

**Si consume más:**

1. Cambiar a Porcupine (más ligero)
2. Usar modelo STT más pequeño:

```bash
python jarvis_voice_daemon.py --stt-model tiny
```

3. Reducir sensibilidad (menos procesos falsos)

### TTS no funciona

```bash
# Deshabilitar TTS y usar solo texto
python jarvis_voice_daemon.py --no-tts
```

---

## 🔒 Seguridad

- ✅ **Offline** - Wake word + STT corren local
- ✅ **Sin telemetría** - Porcupine no envía datos (solo valida AccessKey)
- ✅ **Sistema de permisos** - Herramientas críticas requieren confirmación
- ⚠️ **Audio grabado** - Se guarda temporalmente durante transcripción
  - Se elimina automáticamente después
  - Ubicación: `%TEMP%/jarvis_command_*.wav`

---

## 📊 Performance

### Consumo de recursos

| Componente | CPU Idle | CPU Active | RAM |
|------------|----------|------------|-----|
| Porcupine wake | 1-2% | - | ~30MB |
| Vosk wake | 5-10% | - | ~100MB |
| faster-whisper (base) | - | 20-40% | ~500MB |
| JARVIS orchestrator | <1% | 5-15% | ~200MB |
| **Total (Porcupine)** | **~2-3%** | **~30-60%** | **~730MB** |

### Latencia

| Etapa | Tiempo |
|-------|--------|
| Wake word detect | <100ms |
| Recording (5s) | 5000ms |
| Transcription (base) | 500-1500ms |
| Tool execution | 100-2000ms |
| TTS | 500-2000ms |
| **Total (wake → response)** | **~7-11s** |

---

## 🔧 Desarrollo

### Extender wake word detector

```python
from jarvis.voice.wake_word import WakeWordDetector

# Custom callback
def on_wake():
    print("¡Despertado!")
    # Tu lógica aquí

detector = WakeWordDetector(engine="porcupine", access_key="...")
detector.start_background(callback=on_wake)
```

### Integrar con otro sistema

```python
from jarvis_voice_daemon import JarvisVoiceDaemon

daemon = JarvisVoiceDaemon(
    wake_engine="porcupine",
    access_key="...",
    wake_word="jarvis",
    stt_model="base",
)

# Override callback
def custom_on_wake():
    # Tu lógica
    pass

daemon._on_wake_word = custom_on_wake
daemon.start()
```

---

## 🆚 Comparación con CLI

| Feature | CLI (`jarvis_cli.py`) | Voice Daemon |
|---------|----------------------|--------------|
| Input | Texto | Voz |
| Activation | Manual | Wake word |
| Background | No | Sí |
| Latency | <1s | ~7-11s |
| CPU idle | 0% | 2-10% |
| RAM | ~200MB | ~730MB |
| Use case | Scripting, precisión | Manos libres |

**Recomendación:**
- **CLI** → Tareas rápidas, scripting, debugging
- **Voice Daemon** → Control manos libres, mientras trabajas en otra cosa

---

## 🎓 Tips de Uso

### 1. Wake word consistente

Di "Jarvis" de forma clara, sin gritar. Porcupine entrena con voz normal.

### 2. Espera el beep/confirmación

Después de "Jarvis", espera la señal antes de hablar.

### 3. Comandos cortos y claros

**✅ Bueno:** "Abre Brave"
**❌ Malo:** "Eh... mmm... podrías abrir el navegador Brave por favor si no es mucha molestia"

### 4. Usa nombres exactos

**✅ Bueno:** "Git status"
**❌ Malo:** "Mira el estado del git"

### 5. Silencio al grabar

Los 5 segundos de grabación son sensibles a ruido. Evita teclear/mover mouse.

### 6. Combina CLI + Voice

- **Voice** para tareas mientras trabajas
- **CLI** para comandos complejos/debugging

---

## 📝 Roadmap

- [ ] **Multi-wake word** - Diferentes nombres para diferentes perfiles
- [ ] **Continuous conversation** - Modo diálogo sin repetir wake word
- [ ] **Voice activity detection** - Grabación automática (sin 5s fijos)
- [ ] **Custom wake words** - Entrenar tus propias palabras (Porcupine custom)
- [ ] **Cloud STT fallback** - Google/Azure STT si faster-whisper falla
- [ ] **Sistema tray icon** - Control desde barra de tareas
- [ ] **Hotkey activation** - Win+J como alternativa a wake word
- [ ] **Voice profiles** - Reconocer usuarios distintos

---

## 🤝 Contributing

Mejoras bienvenidas:

1. Fork repo
2. Crear branch: `git checkout -b feature/wake-word-x`
3. Commit: `git commit -m "Add feature X"`
4. Push: `git push origin feature/wake-word-x`
5. Pull request

---

## 📄 License

MIT

---

## 🔗 Enlaces

- **Porcupine Console:** https://console.picovoice.ai/
- **Vosk Models:** https://alphacephei.com/vosk/models
- **faster-whisper:** https://github.com/SYSTRAN/faster-whisper
- **JARVIS Main README:** [../README.md](../README.md)
- **Tool System Guide:** [TOOL_SYSTEM_GUIDE.md](guides/TOOL_SYSTEM_GUIDE.md)
