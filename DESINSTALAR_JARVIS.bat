@echo off
REM Desinstalador de JARVIS Voice

echo ============================================================
echo DESINSTALADOR - JARVIS VOICE
echo ============================================================
echo.
echo Este script eliminara:
echo   - Procesos de JARVIS en ejecucion
echo   - Acceso directo del Escritorio
echo   - Acceso directo del Inicio automatico
echo   - Archivos de log
echo.
echo NO eliminara:
echo   - Codigo fuente del proyecto
echo   - Modelo Vosk descargado
echo   - Dependencias Python instaladas
echo.
pause

REM ============================================================
REM 1. DETENER PROCESOS
REM ============================================================
echo.
echo [1/4] Deteniendo JARVIS Voice...
taskkill /F /IM python.exe /T >nul 2>&1
if exist .jarvis_stop del .jarvis_stop
echo [OK] Procesos detenidos
timeout /t 2 /nobreak >nul

REM ============================================================
REM 2. ELIMINAR ACCESO DIRECTO DEL ESCRITORIO
REM ============================================================
echo.
echo [2/4] Eliminando acceso directo del Escritorio...
set DESKTOP=%USERPROFILE%\Desktop
if exist "%DESKTOP%\JARVIS Voice.lnk" (
    del "%DESKTOP%\JARVIS Voice.lnk"
    echo [OK] Acceso directo eliminado
) else (
    echo [SKIP] No existe acceso directo
)
timeout /t 2 /nobreak >nul

REM ============================================================
REM 3. ELIMINAR DEL INICIO AUTOMATICO
REM ============================================================
echo.
echo [3/4] Eliminando del inicio automatico de Windows...
set STARTUP_FOLDER=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
if exist "%STARTUP_FOLDER%\JARVIS Voice.lnk" (
    del "%STARTUP_FOLDER%\JARVIS Voice.lnk"
    echo [OK] Eliminado del inicio automatico
) else (
    echo [SKIP] No estaba en inicio automatico
)
timeout /t 2 /nobreak >nul

REM ============================================================
REM 4. LIMPIAR ARCHIVOS DE LOG
REM ============================================================
echo.
echo [4/4] Eliminar archivos de log?
echo.
choice /C SN /M "Eliminar logs (S=Si, N=No)"
if errorlevel 2 goto skip_logs

if exist logs (
    del /Q logs\*.log >nul 2>&1
    echo [OK] Logs eliminados
) else (
    echo [SKIP] No hay logs
)

:skip_logs

REM ============================================================
REM COMPLETADO
REM ============================================================
echo.
echo ============================================================
echo DESINSTALACION COMPLETADA
echo ============================================================
echo.
echo JARVIS Voice ha sido desinstalado.
echo.
echo Para eliminar completamente:
echo   1. Desinstala Python (Panel de Control)
echo   2. Elimina esta carpeta del proyecto
echo.
echo Para reinstalar:
echo   - Ejecuta: INSTALAR_JARVIS.bat
echo.
pause
