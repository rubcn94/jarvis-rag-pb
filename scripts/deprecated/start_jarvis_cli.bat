@echo off
REM Start Jarvis CLI Mode
echo ========================================
echo   JARVIS AI ASSISTANT - CLI MODE
echo ========================================
echo.

REM Get current script directory (portable)
cd /d "%~dp0"

python jarvis_main.py --mode cli

pause
