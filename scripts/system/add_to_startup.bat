@echo off
REM Add JARVIS Voice to Windows Startup
REM Creates a shortcut in the Startup folder

echo ========================================
echo   Adding JARVIS to Windows Startup
echo ========================================
echo.

REM Get the path to Startup folder
set STARTUP_FOLDER=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup

REM Get the full path to START_JARVIS_VOICE.bat
set JARVIS_PATH=%~dp0..\..\START_JARVIS_VOICE.bat

echo Creating startup shortcut...
echo Target: %JARVIS_PATH%
echo Startup folder: %STARTUP_FOLDER%
echo.

REM Create shortcut using PowerShell
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%STARTUP_FOLDER%\JARVIS Voice.lnk'); $Shortcut.TargetPath = '%JARVIS_PATH%'; $Shortcut.WorkingDirectory = '%~dp0..\..'; $Shortcut.WindowStyle = 7; $Shortcut.Description = 'JARVIS Voice Assistant - Wake Word Detection'; $Shortcut.Save()"

if %errorlevel% equ 0 (
    echo.
    echo [OK] JARVIS added to startup successfully!
    echo.
    echo It will start automatically on next login.
    echo Location: %STARTUP_FOLDER%\JARVIS Voice.lnk
    echo.
) else (
    echo.
    echo [ERROR] Failed to create startup shortcut
    echo.
)

pause
