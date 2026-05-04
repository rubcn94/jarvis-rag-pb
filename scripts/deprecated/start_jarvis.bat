@echo off
REM Start Jarvis in Text Mode
echo ========================================
echo   JARVIS AI ASSISTANT
echo ========================================
echo.

REM Get current script directory (portable)
cd /d "%~dp0"

REM Verificar Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado
    pause
    exit /b 1
)

REM Verificar instalacion
python -c "import whisper" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Jarvis no instalado
    echo Ejecuta: INSTALL_UNIVERSAL.bat
    pause
    exit /b 1
)

echo [INFO] Iniciando Jarvis en modo texto interactivo...
echo.
python jarvis_main.py --mode text

pause
