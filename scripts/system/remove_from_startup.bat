@echo off
REM Remove JARVIS Voice from Windows Startup

echo ========================================
echo   Removing JARVIS from Startup
echo ========================================
echo.

REM Get the path to Startup folder
set STARTUP_FOLDER=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set SHORTCUT_PATH=%STARTUP_FOLDER%\JARVIS Voice.lnk

if exist "%SHORTCUT_PATH%" (
    del "%SHORTCUT_PATH%"
    echo [OK] JARVIS removed from startup
    echo.
) else (
    echo [INFO] JARVIS was not in startup
    echo.
)

pause
