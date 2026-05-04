@echo off
REM ========================================
REM   JARVIS - Package for Distribution
REM   Crea un ZIP listo para distribuir
REM ========================================
cls
echo ========================================
echo   JARVIS - Empaquetado Universal
echo ========================================
echo.
echo Este script creara un archivo ZIP con:
echo  - Todos los archivos necesarios
echo  - Instalador universal
echo  - Scripts portables (sin rutas hardcoded)
echo  - Documentacion completa
echo.
pause

REM Get current directory
set "PROJECT_DIR=%cd%"
set "OUTPUT_DIR=%USERPROFILE%\Desktop"
set "ZIP_NAME=JARVIS_Universal_%date:~-4%%date:~3,2%%date:~0,2%.zip"

echo.
echo [1/4] Limpiando archivos temporales...
del /q /s *.pyc >nul 2>&1
del /q /s *.log >nul 2>&1
for /d /r %%d in (__pycache__) do @if exist "%%d" rd /s /q "%%d"
for /d /r %%d in (.pytest_cache) do @if exist "%%d" rd /s /q "%%d"
echo [OK] Archivos temporales eliminados

echo.
echo [2/4] Verificando archivos criticos...
set /a missing=0

if not exist "INSTALL_UNIVERSAL.bat" (
    echo [FAIL] INSTALL_UNIVERSAL.bat no encontrado
    set /a missing+=1
)
if not exist "JARVIS_START.bat" (
    echo [FAIL] JARVIS_START.bat no encontrado
    set /a missing+=1
)
if not exist "jarvis\__init__.py" (
    echo [FAIL] jarvis\__init__.py no encontrado
    set /a missing+=1
)
if not exist "requirements.txt" (
    echo [FAIL] requirements.txt no encontrado
    set /a missing+=1
)

if %missing% GTR 0 (
    echo.
    echo [ERROR] Faltan %missing% archivos criticos
    pause
    exit /b 1
)
echo [OK] Todos los archivos criticos presentes

echo.
echo [3/4] Creando archivo ZIP...
echo Destino: %OUTPUT_DIR%\%ZIP_NAME%

REM Exclude directories
set "EXCLUDE_DIRS=_TO_DELETE .git .vscode __pycache__ .pytest_cache logs temp"

REM Create ZIP using PowerShell
powershell -Command "& { ^
    $source = '%PROJECT_DIR%'; ^
    $destination = '%OUTPUT_DIR%\%ZIP_NAME%'; ^
    $exclude = @('_TO_DELETE', '.git', '.vscode', '__pycache__', '.pytest_cache', 'logs', '*.log', '*.pyc'); ^
    Get-ChildItem -Path $source -Recurse | ^
    Where-Object { ^
        $item = $_; ^
        -not ($exclude | Where-Object { $item.FullName -like \"*$_*\" }) ^
    } | ^
    Compress-Archive -DestinationPath $destination -Update; ^
}"

if errorlevel 1 (
    echo [ERROR] Fallo al crear ZIP
    pause
    exit /b 1
)
echo [OK] ZIP creado exitosamente

echo.
echo [4/4] Verificando contenido del ZIP...
powershell -Command "& { ^
    $zip = '%OUTPUT_DIR%\%ZIP_NAME%'; ^
    if (Test-Path $zip) { ^
        $size = (Get-Item $zip).Length / 1MB; ^
        Write-Host \"[OK] Tamano: $([math]::Round($size, 2)) MB\"; ^
    } else { ^
        Write-Host '[FAIL] ZIP no encontrado'; ^
        exit 1; ^
    } ^
}"

echo.
echo ========================================
echo   EMPAQUETADO COMPLETADO
echo ========================================
echo.
echo Archivo creado:
echo %OUTPUT_DIR%\%ZIP_NAME%
echo.
echo INSTRUCCIONES PARA EL USUARIO:
echo.
echo 1. Descomprime el ZIP en cualquier carpeta
echo 2. Ejecuta: INSTALL_UNIVERSAL.bat
echo 3. Sigue las instrucciones en pantalla
echo 4. Listo para usar!
echo.
echo ========================================
pause

REM Open folder
explorer /select,"%OUTPUT_DIR%\%ZIP_NAME%"
