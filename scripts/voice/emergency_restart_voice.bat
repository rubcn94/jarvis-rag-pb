@echo off
REM Emergency restart for JARVIS voice daemon
REM Kills all Python processes and restarts fresh

echo ============================================================
echo JARVIS Voice - Emergency Restart
echo ============================================================
echo.

echo [1/4] Killing all Python processes...
taskkill /F /IM python.exe /T 2>nul
timeout /t 2 >nul

echo [2/4] Removing stop file if exists...
if exist .jarvis_stop del .jarvis_stop

echo [3/4] Clearing Python cache...
for /d /r . %%d in (__pycache__) do @if exist "%%d" rd /s /q "%%d"
del /s /q *.pyc 2>nul

echo [4/4] Starting fresh daemon with watchdog...
echo.
python jarvis_voice_watchdog.py

echo.
echo Done
pause
