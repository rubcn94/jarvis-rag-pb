@echo off
REM JARVIS Voice Daemon - Background Mode
REM Starts in background, doesn't block console

REM Kill any existing instances first
call scripts\system\kill_jarvis_instances.bat

echo ============================================================
echo JARVIS Voice Daemon - Background Mode
echo ============================================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found
    pause
    exit /b 1
)

echo Starting JARVIS Voice in background...
echo.

REM Start in minimized window that can be closed
start "JARVIS Voice" /MIN python bin\jarvis_voice_watchdog.py

echo ============================================================
echo JARVIS Voice started successfully!
echo ============================================================
echo.
echo - Status widget should appear in taskbar
echo - Say "jarvis" + your command
echo - TTS voice feedback enabled
echo.
echo Logs: logs\jarvis_daemon.log
echo.
echo You can close this window - JARVIS keeps running
echo To stop: Create file .jarvis_stop
echo.
timeout /t 5 /nobreak >nul
