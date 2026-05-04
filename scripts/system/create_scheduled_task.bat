@echo off
REM Create a Windows Scheduled Task to run JARVIS at startup
REM More reliable than Startup folder (runs even if logged out)

echo ========================================
echo   Creating Scheduled Task for JARVIS
echo ========================================
echo.

set TASK_NAME="JARVIS Voice Assistant"
set JARVIS_PATH=%~dp0..\..\JARVIS_VOICE.bat

echo Task Name: %TASK_NAME%
echo Script: %JARVIS_PATH%
echo.

REM Delete existing task if exists
schtasks /Delete /TN %TASK_NAME% /F >nul 2>&1

REM Create new task
echo Creating task...
schtasks /Create /TN %TASK_NAME% /TR "\"%JARVIS_PATH%\"" /SC ONLOGON /RL HIGHEST /F

if %errorlevel% equ 0 (
    echo.
    echo [OK] Scheduled task created successfully!
    echo.
    echo JARVIS will start automatically on login.
    echo.
    echo To manage: Win+R -> taskschd.msc
    echo.
) else (
    echo.
    echo [ERROR] Failed to create scheduled task
    echo Run this script as Administrator
    echo.
)

pause
