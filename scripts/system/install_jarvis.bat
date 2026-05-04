@echo off
REM Jarvis Installation Script
echo ========================================
echo   JARVIS AI ASSISTANT - INSTALLATION
echo ========================================
echo.

REM Verificar Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado en PATH
    echo Descarga Python desde: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] Instalando dependencias RAG existentes...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Fallo instalando dependencias RAG
    pause
    exit /b 1
)
echo [OK] RAG dependencies instaladas
echo.

echo [2/4] Instalando dependencias Jarvis adicionales...
pip install openai-whisper sounddevice pyttsx3 psutil python-dotenv
if errorlevel 1 (
    echo [ERROR] Fallo instalando dependencias Jarvis
    pause
    exit /b 1
)
echo [OK] Jarvis dependencies instaladas
echo.

echo [3/4] Verificando Ollama...
ollama list >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Ollama no detectado
    echo Instala Ollama desde: https://ollama.com/download
    echo O usa --llm-provider openai con API key
) else (
    echo [OK] Ollama detectado
)
echo.

echo [4/4] Descargando modelo Whisper base (primera vez solamente)...
python -c "import whisper; whisper.load_model('base')"
if errorlevel 1 (
    echo [WARNING] No se pudo predescargar Whisper (se descargara al usarlo)
) else (
    echo [OK] Whisper base descargado
)
echo.

echo ========================================
echo   INSTALACION COMPLETADA
echo ========================================
echo.
echo Prueba Jarvis con:
echo   python jarvis_main.py --mode text
echo.
echo Ver documentacion completa:
echo   JARVIS_README.md
echo.
pause
