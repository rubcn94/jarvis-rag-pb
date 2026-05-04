@echo off
REM JARVIS Voice Daemon Launcher for Windows
REM Starts voice control service in background

echo ============================================================
echo JARVIS Voice Daemon Launcher
echo ============================================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found in PATH
    echo Install Python from: https://www.python.org/downloads/
    pause
    exit /b 1
)

REM Check if daemon is already running
tasklist /FI "IMAGENAME eq python.exe" /FI "WINDOWTITLE eq JARVIS Voice Daemon*" 2>nul | find /I /N "python.exe">nul
if "%ERRORLEVEL%"=="0" (
    echo [WARNING] JARVIS Voice Daemon may already be running
    echo.
    choice /C YN /M "Continue anyway?"
    if errorlevel 2 exit /b 0
)

REM Launch options
echo Select launch mode:
echo   1. Interactive setup (recommended for first run)
echo   2. Quick start (with saved config)
echo   3. Background mode (hidden window)
echo.

set /p mode="Mode [1/2/3]: "

if "%mode%"=="1" goto interactive
if "%mode%"=="2" goto quick
if "%mode%"=="3" goto background

echo Invalid choice
pause
exit /b 1

:interactive
echo.
echo Starting interactive setup...
python jarvis_voice_daemon.py --interactive
goto end

:quick
echo.
echo Starting with saved config...
echo (Make sure PORCUPINE_ACCESS_KEY is set in environment)
python jarvis_voice_daemon.py
goto end

:background
echo.
echo Starting in background (minimized)...
echo.
echo To stop daemon:
echo   1. Create file: .jarvis_stop
echo   2. Or kill process: taskkill /F /IM python.exe /FI "WINDOWTITLE eq JARVIS*"
echo.
start /B /MIN python jarvis_voice_daemon.py
echo Daemon started in background
timeout /t 2 >nul
goto end

:end
echo.
echo Launcher finished
pause
