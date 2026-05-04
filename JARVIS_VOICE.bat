@echo off
REM JARVIS Voice Daemon with Auto-Restart Watchdog
REM Starts voice daemon with automatic restart on crash

REM Kill any existing instances first
call scripts\system\kill_jarvis_instances.bat

echo ============================================================
echo JARVIS Voice Daemon with Auto-Restart
echo ============================================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found in PATH
    pause
    exit /b 1
)

echo Starting watchdog service...
echo.
echo Features:
echo   - Auto-restart on crash
echo   - Logging to logs\jarvis_daemon.log
echo   - Max 10 restarts per hour (prevents crash loops)
echo.
echo To stop daemon:
echo   1. Press Ctrl+C
echo   2. Or create file: .jarvis_stop
echo.
echo ============================================================
echo.

REM Start watchdog (already in project root)
cd /d "%~dp0"
python bin\jarvis_voice_watchdog.py

echo.
echo Watchdog stopped
pause
