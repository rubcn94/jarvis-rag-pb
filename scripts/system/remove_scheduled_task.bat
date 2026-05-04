@echo off
REM Remove JARVIS Scheduled Task

echo ========================================
echo   Removing JARVIS Scheduled Task
echo ========================================
echo.

set TASK_NAME="JARVIS Voice Assistant"

schtasks /Delete /TN %TASK_NAME% /F

if %errorlevel% equ 0 (
    echo [OK] Task removed successfully
) else (
    echo [INFO] Task not found or already removed
)

echo.
pause
