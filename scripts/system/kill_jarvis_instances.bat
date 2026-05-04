@echo off
REM Kill all running JARVIS instances before starting a new one
REM Prevents duplicate processes and audio conflicts

echo ========================================
echo   Killing existing JARVIS instances
echo ========================================
echo.

REM Kill all Python processes (includes Jarvis daemons)
powershell -Command "Stop-Process -Name python -Force -ErrorAction SilentlyContinue"

REM Wait a bit for cleanup
timeout /t 1 /nobreak >nul

REM Clean pycache to avoid stale code
echo Cleaning Python cache...
powershell -Command "Get-ChildItem -Path . -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue"
powershell -Command "Get-ChildItem -Path . -Recurse -File -Filter '*.pyc' | Remove-Item -Force -ErrorAction SilentlyContinue"

echo.
echo [OK] All JARVIS instances killed
echo.
