@echo off
REM Start JARVIS Voice Daemon in background (hidden window)

start /B /MIN pythonw jarvis_voice_daemon.py --engine vosk --model-path models/vosk-model-small-es-0.42 --wake-word jarvis

echo JARVIS Voice Daemon started in background
echo.
echo To stop: run stop_voice_daemon.bat
timeout /t 3 >nul
