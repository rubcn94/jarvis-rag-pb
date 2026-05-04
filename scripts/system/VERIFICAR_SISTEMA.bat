@echo off
cls
REM ========================================
REM   JARVIS - System Verification
REM   Verifica que todo este correcto
REM ========================================
echo ========================================
echo   JARVIS System Verification
echo ========================================
echo.

REM Initialize counters
set /a passed=0
set /a failed=0

REM ========================================
REM Test 1: Python
REM ========================================
echo [1/8] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [FAIL] Python no encontrado
    set /a failed+=1
) else (
    python --version
    echo [OK] Python detectado
    set /a passed+=1
)
echo.

REM ========================================
REM Test 2: pip
REM ========================================
echo [2/8] Verificando pip...
pip --version >nul 2>&1
if errorlevel 1 (
    echo [FAIL] pip no encontrado
    set /a failed+=1
) else (
    pip --version
    echo [OK] pip detectado
    set /a passed+=1
)
echo.

REM ========================================
REM Test 3: Required files
REM ========================================
echo [3/8] Verificando archivos del proyecto...
if not exist "app_desktop_full.py" (
    echo [FAIL] app_desktop_full.py no encontrado
    set /a failed+=1
) else (
    echo [OK] app_desktop_full.py encontrado
    set /a passed+=1
)
echo.

REM ========================================
REM Test 4: JARVIS module
REM ========================================
echo [4/8] Verificando modulo JARVIS...
if not exist "jarvis\__init__.py" (
    echo [FAIL] jarvis/__init__.py no encontrado
    set /a failed+=1
) else (
    echo [OK] Modulo JARVIS encontrado
    set /a passed+=1
)
echo.

REM ========================================
REM Test 5: Dependencies check
REM ========================================
echo [5/8] Verificando dependencias Python...
python -c "import openai, whisper, sounddevice, pyttsx3, psutil" >nul 2>&1
if errorlevel 1 (
    echo [WARN] Algunas dependencias faltan (ejecuta INSTALL_UNIVERSAL.bat)
    set /a failed+=1
) else (
    echo [OK] Dependencias principales instaladas
    set /a passed+=1
)
echo.

REM ========================================
REM Test 6: Ollama (optional)
REM ========================================
echo [6/8] Verificando Ollama (opcional)...
ollama list >nul 2>&1
if errorlevel 1 (
    echo [WARN] Ollama no instalado (opcional)
    echo       Instala desde: https://ollama.com/download
) else (
    echo [OK] Ollama detectado
    set /a passed+=1
)
echo.

REM ========================================
REM Test 7: .env file (optional)
REM ========================================
echo [7/8] Verificando configuracion (.env)...
if exist ".env" (
    echo [OK] Archivo .env encontrado
    set /a passed+=1
) else (
    echo [INFO] Sin archivo .env (opcional)
    echo        Crea .env con OPENAI_API_KEY si usas OpenAI
)
echo.

REM ========================================
REM Test 8: Desktop shortcut
REM ========================================
echo [8/8] Verificando acceso directo...
set "DesktopPath=%USERPROFILE%\Desktop"
if exist "%DesktopPath%\JARVIS Assistant.lnk" (
    echo [OK] Acceso directo encontrado en escritorio
    set /a passed+=1
) else (
    echo [INFO] Sin acceso directo
    echo        Ejecuta: create_desktop_shortcut.ps1
)
echo.

REM ========================================
REM Summary
REM ========================================
echo ========================================
echo   RESUMEN
echo ========================================
echo.
echo Tests pasados: %passed%
echo Tests fallidos: %failed%
echo.

if %failed% GTR 0 (
    echo [ACCION REQUERIDA]
    echo Ejecuta: INSTALL_UNIVERSAL.bat
    echo.
) else (
    echo [TODO CORRECTO]
    echo JARVIS esta listo para usar!
    echo.
    echo Ejecuta: JARVIS_START.bat
    echo.
)

echo ========================================
pause
