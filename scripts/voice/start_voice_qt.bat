@echo off
REM JARVIS Voice Daemon - Qt Integrated Version
REM Uses proper Qt event loop integration (no frozen widget)

echo ============================================================
echo JARVIS Voice Daemon - Qt Integration
echo ============================================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found
    pause
    exit /b 1
)

echo Starting JARVIS with Qt integration...
echo.
echo Features:
echo   - Responsive widget (proper Qt event loop)
echo   - Wake word detection in background thread
echo   - All commands work normally
echo.
echo To stop: Ctrl+C or create .jarvis_stop
echo.
echo ============================================================
echo.

REM Start Qt version directly
python jarvis_voice_daemon_qt.py --model-path models/vosk-model-small-es-0.42

echo.
echo Daemon stopped
pause
