@echo off
cls
REM ========================================
REM   JARVIS AI ASSISTANT
REM   Universal Installation Script
REM   Works on ANY Windows PC
REM ========================================
echo ========================================
echo   JARVIS AI ASSISTANT
echo   Instalacion Universal
echo ========================================
echo.
echo Este instalador:
echo  - Detecta automaticamente tu sistema
echo  - Instala todas las dependencias
echo  - Crea acceso directo en tu escritorio
echo  - Funciona en cualquier PC Windows
echo.
pause

REM ========================================
REM Step 1: Verify Python
REM ========================================
echo.
echo [1/6] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado en PATH
    echo.
    echo ACCION REQUERIDA:
    echo 1. Descarga Python desde: https://www.python.org/downloads/
    echo 2. Durante instalacion, marca "Add Python to PATH"
    echo 3. Ejecuta este instalador de nuevo
    echo.
    pause
    exit /b 1
)
python --version
echo [OK] Python detectado
echo.

REM ========================================
REM Step 2: Install RAG dependencies
REM ========================================
echo [2/6] Instalando dependencias RAG...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Fallo instalando dependencias RAG
    pause
    exit /b 1
)
echo [OK] Dependencias RAG instaladas
echo.

REM ========================================
REM Step 3: Install JARVIS dependencies
REM ========================================
echo [3/6] Instalando dependencias JARVIS...
pip install openai-whisper sounddevice pyttsx3 psutil python-dotenv
if errorlevel 1 (
    echo [WARNING] Algunas dependencias fallaron (no critico)
)
echo [OK] Dependencias JARVIS instaladas
echo.

REM ========================================
REM Step 4: Verify Ollama
REM ========================================
echo [4/6] Verificando Ollama...
ollama list >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Ollama no detectado
    echo.
    echo OPCIONAL (recomendado para uso offline):
    echo Instala Ollama desde: https://ollama.com/download
    echo.
    echo O puedes usar OpenAI API (requiere API key)
    echo.
) else (
    echo [OK] Ollama detectado
    ollama list
)
echo.

REM ========================================
REM Step 5: Download Whisper model
REM ========================================
echo [5/6] Descargando modelo Whisper (primera vez solamente)...
python -c "import whisper; whisper.load_model('base')"
if errorlevel 1 (
    echo [WARNING] No se pudo predescargar Whisper
    echo (se descargara automaticamente al usarlo)
) else (
    echo [OK] Whisper base descargado
)
echo.

REM ========================================
REM Step 6: Create Desktop Shortcut
REM ========================================
echo [6/6] Creando acceso directo en escritorio...
powershell -ExecutionPolicy Bypass -File "create_desktop_shortcut.ps1"
echo.

REM ========================================
REM Installation Complete
REM ========================================
cls
echo ========================================
echo   INSTALACION COMPLETADA
echo ========================================
echo.
echo JARVIS esta listo para usar!
echo.
echo FORMAS DE EJECUTAR JARVIS:
echo.
echo 1. Doble click en "JARVIS Assistant" en tu escritorio
echo 2. Ejecuta: JARVIS_START.bat
echo 3. Menu completo: START_AQUI.bat
echo.
echo MODOS DISPONIBLES:
echo  - GUI Desktop (recomendado)
echo  - CLI Terminal
echo  - Voice Assistant
echo.
echo DOCUMENTACION:
echo  - README.md
echo  - JARVIS_README.md
echo  - START_AQUI.md
echo.
echo ========================================
echo   Presiona cualquier tecla para salir
echo ========================================
pause >nul
