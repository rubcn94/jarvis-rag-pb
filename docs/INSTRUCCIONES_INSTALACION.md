# 🤖 JARVIS AI Assistant - Instalación Universal

## 📦 Instalación Rápida (3 minutos)

### Windows (Cualquier PC)

1. **Descomprime** el archivo RAG.zip en cualquier carpeta
2. **Doble click** en: `INSTALL_UNIVERSAL.bat`
3. **Espera** que termine la instalación
4. **Listo!** Encontrarás "JARVIS Assistant" en tu escritorio

---

## ⚙️ Requisitos Previos

### Obligatorio
- **Windows 10/11** (64-bit)
- **Python 3.10+** → [Descargar aquí](https://www.python.org/downloads/)
  - ⚠️ **IMPORTANTE:** Marca "Add Python to PATH" durante la instalación

### Opcional (Recomendado)
- **Ollama** (para usar modelos locales offline) → [Descargar aquí](https://ollama.com/download)
- Alternativamente: **OpenAI API Key** (para usar GPT-4)

---

## 🚀 Formas de Ejecutar JARVIS

### 1. Modo GUI (Recomendado)
```bash
# Doble click en el acceso directo del escritorio
# O ejecuta:
JARVIS_START.bat
```

### 2. Menu Interactivo
```bash
START_AQUI.bat
```
Opciones:
- GUI Desktop
- CLI Terminal
- Tests
- Crear acceso directo
- Ver documentación

### 3. Modo CLI (Terminal)
```bash
python jarvis_cli.py
```

### 4. Modo Voz
```bash
start_jarvis_voice.bat
```

---

## 🛠️ Configuración

### Usar Ollama (Local/Offline)
```bash
# Instala Ollama desde: https://ollama.com/download
# Luego descarga un modelo:
ollama pull llama3.2
```

### Usar OpenAI API
Crea archivo `.env` en la carpeta del proyecto:
```env
OPENAI_API_KEY=tu_api_key_aqui
```

---

## 📂 Estructura del Proyecto

```
RAG/
├── INSTALL_UNIVERSAL.bat    ← Instalador principal
├── JARVIS_START.bat         ← Lanzador rápido
├── START_AQUI.bat           ← Menu interactivo
├── app_desktop_full.py      ← GUI Desktop
├── jarvis_cli.py            ← CLI Terminal
├── jarvis/                  ← Módulo JARVIS
│   ├── orchestrator.py
│   ├── tools/
│   └── ...
├── requirements.txt         ← Dependencias
└── README.md                ← Documentación completa
```

---

## 🐛 Solución de Problemas

### Error: "Python no encontrado"
```bash
# Solución:
1. Instala Python desde: https://www.python.org/downloads/
2. Durante instalación marca "Add Python to PATH"
3. Reinicia el terminal
4. Ejecuta INSTALL_UNIVERSAL.bat de nuevo
```

### Error: "ModuleNotFoundError"
```bash
# Solución:
pip install -r requirements.txt
pip install openai-whisper sounddevice pyttsx3 psutil python-dotenv
```

### Error: "Ollama not found"
```bash
# Solución 1: Instalar Ollama (recomendado)
https://ollama.com/download

# Solución 2: Usar OpenAI API
# Crea archivo .env con tu OPENAI_API_KEY
```

### GUI no abre / Pantalla negra
```bash
# Verifica logs:
python app_desktop_full.py

# Si hay errores de dependencias:
INSTALL_UNIVERSAL.bat
```

---

## 📖 Documentación Completa

- **README.md** - Documentación técnica completa
- **JARVIS_README.md** - Guía de uso JARVIS
- **START_AQUI.md** - Guía de inicio rápido

---

## 🎯 Funcionalidades

### Herramientas Disponibles
- 🌐 **Navegación Web** - Abre URLs automáticamente
- 🔍 **Búsqueda Google** - Busca información en tiempo real
- 📧 **Gmail** - Lee, envía, gestiona emails
- 📅 **Google Calendar** - Gestión de eventos
- 💾 **Google Drive** - Acceso a archivos
- 🖥️ **Control del Sistema** - Gestión de aplicaciones
- 📝 **Gestión de Archivos** - CRUD completo
- 🧮 **Calculadora** - Operaciones matemáticas
- ⏰ **Temporizadores** - Alarmas y recordatorios

### Modos de Operación
- **Text Mode** - Conversación por texto
- **Voice Mode** - Asistente de voz (Whisper STT + pyttsx3 TTS)
- **Desktop GUI** - Interfaz gráfica completa
- **CLI** - Terminal interactivo

---

## 📝 Licencia

MIT License - Uso libre

---

## 🤝 Soporte

Si encuentras problemas:
1. Revisa la sección "Solución de Problemas" arriba
2. Verifica que Python y dependencias estén instalados
3. Consulta los logs de error

---

## 🎉 ¡Listo para Usar!

Ejecuta `JARVIS_START.bat` o doble click en el acceso directo del escritorio.

**Enjoy! 🚀**
