@echo off
REM Quick launcher for JARVIS Voice Daemon with Vosk

echo ============================================================
echo JARVIS Voice Daemon - Quick Start
echo ============================================================
echo.
echo Engine: Vosk (offline)
echo Wake word: "jarvis"
echo.
echo Di "Jarvis" para activar el asistente
echo Presiona Ctrl+C para detener
echo.
echo ============================================================
echo.

python jarvis_voice_daemon.py --engine vosk --model-path models/vosk-model-small-es-0.42 --wake-word jarvis

pause
