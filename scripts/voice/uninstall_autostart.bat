@echo off
REM Uninstall JARVIS Voice Daemon from Windows Startup

echo ============================================================
echo JARVIS Auto-Start Uninstaller
echo ============================================================
echo.

set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "VBS_FILE=%STARTUP_DIR%\JARVIS_Voice_Daemon.vbs"

if exist "%VBS_FILE%" (
    echo Removing auto-start script...
    del "%VBS_FILE%"

    if not exist "%VBS_FILE%" (
        echo.
        echo ============================================================
        echo SUCCESS - Auto-start removed
        echo ============================================================
        echo.
        echo JARVIS will no longer start automatically
        echo.
    ) else (
        echo.
        echo ERROR: Failed to remove file
        echo Please delete manually: %VBS_FILE%
        echo.
    )
) else (
    echo.
    echo Auto-start is not installed
    echo File not found: %VBS_FILE%
    echo.
)

pause
