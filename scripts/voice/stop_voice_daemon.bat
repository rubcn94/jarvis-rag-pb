@echo off
REM Stop JARVIS Voice Daemon

echo ============================================================
echo Stopping JARVIS Voice Daemon
echo ============================================================
echo.

REM Method 1: Create stop file (graceful)
echo Creating stop file (.jarvis_stop)...
echo stop > .jarvis_stop
timeout /t 2 >nul

REM Method 2: Kill process if still running
echo Checking for running daemon...
tasklist /FI "IMAGENAME eq python.exe" 2>nul | find /I "python.exe" >nul
if "%ERRORLEVEL%"=="0" (
    echo Found Python processes, attempting to stop JARVIS daemon...
    REM Try to find window with JARVIS in title
    taskkill /F /FI "WINDOWTITLE eq *jarvis*" /FI "IMAGENAME eq python.exe" 2>nul

    if errorlevel 1 (
        echo No JARVIS daemon found by window title
    ) else (
        echo Daemon stopped
    )
) else (
    echo No Python processes running
)

echo.
echo Cleanup complete
pause
