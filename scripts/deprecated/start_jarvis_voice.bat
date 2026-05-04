@echo off
REM Start Jarvis in Voice Mode
echo ========================================
echo   JARVIS AI ASSISTANT - VOICE MODE
echo ========================================
echo.
echo REQUISITOS:
echo   - Microfono funcional
echo   - Entorno silencioso
echo   - Wake word: "jarvis"
echo.
echo Presiona Ctrl+C para detener
echo.

REM Get current script directory (portable)
cd /d "%~dp0"

python jarvis_main.py --mode voice

pause
