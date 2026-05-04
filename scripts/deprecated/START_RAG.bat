@echo off
title JARVIS RAG Desktop
cls

echo ========================================
echo    JARVIS RAG Desktop - Starting...
echo ========================================
echo.

cd /d "%~dp0"

echo [*] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found! Install Python first.
    pause
    exit /b 1
)

echo [*] Launching JARVIS RAG Desktop...
echo.

python app_desktop_full.py

if errorlevel 1 (
    echo.
    echo [ERROR] Application crashed. Check errors above.
    pause
)
