@echo off
REM Instalador automático de JARVIS Voice
REM Descarga dependencias, modelo Vosk, y configura todo

echo ============================================================
echo INSTALADOR AUTOMATICO - JARVIS VOICE
echo ============================================================
echo.
echo Este instalador configurara todo lo necesario:
echo   - Dependencias Python
echo   - Modelo Vosk para reconocimiento de voz
echo   - Estructura de directorios
echo   - Acceso directo opcional
echo.
pause

REM ============================================================
REM 1. VERIFICAR PYTHON
REM ============================================================
echo.
echo [1/6] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado
    echo.
    echo Por favor instala Python 3.10 o superior desde:
    echo https://www.python.org/downloads/
    echo.
    echo IMPORTANTE: Durante la instalacion marca "Add Python to PATH"
    pause
    exit /b 1
)
python --version
echo [OK] Python encontrado
timeout /t 2 /nobreak >nul

REM ============================================================
REM 2. CREAR DIRECTORIOS
REM ============================================================
echo.
echo [2/6] Creando estructura de directorios...
if not exist "logs" mkdir logs
if not exist "models" mkdir models
if not exist ".jarvis" mkdir .jarvis
echo [OK] Directorios creados
timeout /t 2 /nobreak >nul

REM ============================================================
REM 3. INSTALAR DEPENDENCIAS
REM ============================================================
echo.
echo [3/6] Instalando dependencias Python...
echo Esta operacion puede tardar varios minutos...
echo.
python -m pip install --upgrade pip >nul 2>&1
pip install -r config/requirements.txt
if errorlevel 1 (
    echo [ERROR] Error instalando dependencias
    echo.
    echo Intenta manualmente: pip install -r config/requirements.txt
    pause
    exit /b 1
)
echo [OK] Dependencias instaladas
timeout /t 2 /nobreak >nul

REM ============================================================
REM 4. DESCARGAR MODELO VOSK
REM ============================================================
echo.
echo [4/6] Descargando modelo de reconocimiento de voz Vosk...
if exist "models\vosk-model-small-es-0.42\conf" (
    echo [SKIP] Modelo ya existe
) else (
    echo Descargando ~40MB, por favor espera...
    python tools/download_vosk_model.py
    if errorlevel 1 (
        echo [ERROR] Error descargando modelo Vosk
        echo.
        echo Descarga manual desde:
        echo https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip
        echo Extrae en: models/vosk-model-small-es-0.42/
        pause
        exit /b 1
    )
    echo [OK] Modelo descargado
)
timeout /t 2 /nobreak >nul

REM ============================================================
REM 5. VERIFICAR INSTALACION
REM ============================================================
echo.
echo [5/6] Verificando instalacion...
python -c "import PyQt6; import vosk; import faster_whisper; import gtts" 2>nul
if errorlevel 1 (
    echo [ERROR] Faltan algunas dependencias
    pause
    exit /b 1
)
echo [OK] Todas las dependencias verificadas
timeout /t 2 /nobreak >nul

REM ============================================================
REM 6. CREAR ACCESO DIRECTO (OPCIONAL)
REM ============================================================
echo.
echo [6/6] Crear acceso directo en el Escritorio?
echo.
choice /C SN /M "Crear acceso directo (S=Si, N=No)"
if errorlevel 2 goto skip_shortcut

echo Creando acceso directo...
set DESKTOP=%USERPROFILE%\Desktop
set JARVIS_PATH=%CD%\START_JARVIS_VOICE.bat
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%DESKTOP%\JARVIS Voice.lnk'); $Shortcut.TargetPath = '%JARVIS_PATH%'; $Shortcut.WorkingDirectory = '%CD%'; $Shortcut.Description = 'JARVIS Voice Assistant'; $Shortcut.Save()"
echo [OK] Acceso directo creado en el Escritorio

:skip_shortcut

REM ============================================================
REM COMPLETADO
REM ============================================================
echo.
echo ============================================================
echo INSTALACION COMPLETADA EXITOSAMENTE
echo ============================================================
echo.
echo JARVIS Voice esta listo para usar!
echo.
echo Para iniciar:
echo   1. Ejecuta: START_JARVIS_VOICE.bat
echo      (o doble clic en el acceso directo del Escritorio)
echo   2. Espera que aparezca el icono en la bandeja
echo   3. Di: "jarvis" + tu comando
echo.
echo Ejemplos de comandos:
echo   - jarvis abre youtube
echo   - jarvis abre youtube y busca aitana
echo   - jarvis busca recetas de pasta
echo.
echo Para detener: Crea archivo .jarvis_stop
echo.
echo Logs en: logs\jarvis_daemon.log
echo.
pause
