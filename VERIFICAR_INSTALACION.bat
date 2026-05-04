@echo off
REM Verifica que JARVIS Voice esté listo para ejecutarse

echo ============================================================
echo VERIFICACION DE INSTALACION - JARVIS VOICE
echo ============================================================
echo.

REM Check Python
echo [1/5] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado. Instala Python 3.10+ desde python.org
    pause
    exit /b 1
) else (
    python --version
    echo [OK] Python encontrado
)
echo.

REM Check dependencies
echo [2/5] Verificando dependencias Python...
python -c "import PyQt6; import vosk; import faster_whisper; import gtts; print('[OK] Dependencias instaladas')" 2>nul
if errorlevel 1 (
    echo [ERROR] Faltan dependencias. Ejecuta: pip install -r config/requirements.txt
    pause
    exit /b 1
)
echo.

REM Check Vosk model
echo [3/5] Verificando modelo Vosk...
if exist "models\vosk-model-small-es-0.42\conf" (
    echo [OK] Modelo Vosk encontrado
) else (
    echo [ERROR] Modelo Vosk no encontrado
    echo Ejecuta: python tools/download_vosk_model.py
    pause
    exit /b 1
)
echo.

REM Check directories
echo [4/5] Verificando estructura de directorios...
if not exist "logs" mkdir logs
if not exist "models" mkdir models
echo [OK] Directorios creados
echo.

REM Check startup scripts
echo [5/5] Verificando scripts de inicio...
if exist "START_JARVIS_VOICE.bat" (
    echo [OK] START_JARVIS_VOICE.bat encontrado
) else (
    echo [ERROR] Falta START_JARVIS_VOICE.bat
    pause
    exit /b 1
)
echo.

echo ============================================================
echo VERIFICACION COMPLETADA - TODO OK
echo ============================================================
echo.
echo Para iniciar JARVIS Voice:
echo   1. Ejecuta: START_JARVIS_VOICE.bat
echo   2. Di: "jarvis" + tu comando
echo.
pause
