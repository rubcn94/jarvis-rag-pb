@echo off
REM Install JARVIS Voice Daemon to Windows Startup

echo ============================================================
echo JARVIS Auto-Start Installer
echo ============================================================
echo.
echo This will add JARVIS Voice Daemon to Windows startup
echo The daemon will start automatically when you log in
echo.

pause

REM Get project root (go up 2 levels from scripts/voice/)
set "JARVIS_DIR=%~dp0..\.."
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "VBS_FILE=%STARTUP_DIR%\JARVIS_Voice_Daemon.vbs"

echo.
echo Creating startup script...
echo Creating: %VBS_FILE%
echo.
echo Using WATCHDOG + Qt integration for:
echo   - Auto-restart on crash
echo   - Responsive widget (no freezing)
echo   - Silent background operation
echo.

REM Create VBS script to run watchdog silently (no window)
(
echo Set WshShell = CreateObject^("WScript.Shell"^)
echo WshShell.Run "cmd /c cd /d ""%JARVIS_DIR%"" && pythonw bin\jarvis_voice_watchdog.py", 0, False
) > "%VBS_FILE%"

if exist "%VBS_FILE%" (
    echo.
    echo ============================================================
    echo SUCCESS - Auto-start installed
    echo ============================================================
    echo.
    echo Location: %VBS_FILE%
    echo.
    echo JARVIS Voice Daemon will start automatically on next login
    echo.
    echo To disable auto-start:
    echo   - Delete file: %VBS_FILE%
    echo   - Or run: uninstall_autostart.bat
    echo.
    echo To start now without rebooting:
    echo   - Run: scripts\voice\start_voice_with_watchdog.bat
    echo.
) else (
    echo.
    echo ERROR: Failed to create startup file
    echo.
)

pause
