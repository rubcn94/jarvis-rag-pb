@echo off
REM JARVIS GUI Desktop - Quick Launcher
REM Launches the full desktop interface

REM Kill any existing instances first
call scripts\system\kill_jarvis_instances.bat

title JARVIS Desktop

echo ========================================
echo   JARVIS Desktop - GUI
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found in PATH
    pause
    exit /b 1
)

echo Starting JARVIS Desktop GUI...
echo.

REM Navigate to project root and launch
cd /d "%~dp0"
python bin\app_desktop_full.py

if errorlevel 1 (
    echo.
    echo [ERROR] Application crashed. Check errors above.
    pause
)
