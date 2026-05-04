@echo off
REM ========================================
REM   JARVIS Desktop - Universal Launcher
REM   Works on any Windows PC
REM ========================================

REM Check Python installation
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado
    echo.
    echo Por favor instala Python desde: https://www.python.org/downloads/
    echo Asegurate de marcar "Add Python to PATH" durante la instalacion
    pause
    exit /b 1
)

REM Check if required files exist
if not exist "app_desktop_full.py" (
    echo [ERROR] app_desktop_full.py no encontrado
    echo Asegurate de ejecutar este script desde la carpeta RAG
    pause
    exit /b 1
)

REM Check if jarvis module exists
if not exist "jarvis\__init__.py" (
    echo [ERROR] Modulo JARVIS no encontrado
    echo Ejecuta primero: install_jarvis.bat
    pause
    exit /b 1
)

echo ========================================
echo   Starting JARVIS Desktop...
echo ========================================
echo.
python app_desktop_full.py

REM Keep window open on error
if errorlevel 1 (
    echo.
    echo ========================================
    echo   ERROR: JARVIS cerro con errores
    echo ========================================
    echo.
    echo Pasos para solucionar:
    echo 1. Ejecuta: install_jarvis.bat
    echo 2. Verifica que Ollama este instalado
    echo 3. Revisa los mensajes de error arriba
    echo.
    pause
)
