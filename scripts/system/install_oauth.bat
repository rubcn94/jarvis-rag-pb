@echo off
REM OAuth 2.0 Quick Setup for JARVIS
REM This installs dependencies and runs the configuration wizard

echo.
echo ╔════════════════════════════════════════════════════════════╗
echo ║                                                            ║
echo ║       JARVIS OAuth 2.0 - Instalacion Rapida               ║
echo ║                                                            ║
echo ╚════════════════════════════════════════════════════════════╝
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python no encontrado. Instala Python 3.10+ primero.
    pause
    exit /b 1
)

echo [1/3] Instalando dependencias OAuth 2.0...
echo.
pip install -q google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client requests

if errorlevel 1 (
    echo.
    echo ❌ Error instalando dependencias
    pause
    exit /b 1
)

echo.
echo ✅ Dependencias instaladas
echo.

echo [2/3] Creando directorios de configuracion...
if not exist "config" mkdir config
if not exist "%USERPROFILE%\.jarvis" mkdir "%USERPROFILE%\.jarvis"
if not exist "%USERPROFILE%\.jarvis\tokens" mkdir "%USERPROFILE%\.jarvis\tokens"

echo ✅ Directorios creados
echo.

echo [3/3] Ejecutando asistente de configuracion...
echo.
python setup_oauth.py

if errorlevel 1 (
    echo.
    echo ❌ Error en configuracion
    pause
    exit /b 1
)

echo.
echo ╔════════════════════════════════════════════════════════════╗
echo ║                                                            ║
echo ║              ✅ Instalacion completada                     ║
echo ║                                                            ║
echo ║  Ahora puedes usar:                                        ║
echo ║    • gmail_oauth (Gmail)                                   ║
echo ║    • gdrive_oauth (Google Drive)                           ║
echo ║    • github_oauth (GitHub)                                 ║
echo ║                                                            ║
echo ╚════════════════════════════════════════════════════════════╝
echo.

pause
