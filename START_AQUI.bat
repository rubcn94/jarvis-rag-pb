@echo off
cls
echo ========================================
echo   RAG System + JARVIS
echo   Inicio Rapido
echo ========================================
echo.
echo Elige una opcion:
echo.
echo 1. Abrir GUI Desktop (Recomendado)
echo 2. JARVIS CLI (Solo Terminal)
echo 3. Test JARVIS Core
echo 4. Test Elasticsearch Features
echo 5. Ver Documentacion (docs/INICIO_RAPIDO.md)
echo 6. Recrear Acceso Directo Desktop
echo 0. Salir
echo.
set /p choice="Opcion (1-6): "

if "%choice%"=="1" goto gui
if "%choice%"=="2" goto cli
if "%choice%"=="3" goto test1
if "%choice%"=="4" goto test2
if "%choice%"=="5" goto docs
if "%choice%"=="6" goto shortcut
if "%choice%"=="0" goto end
goto invalid

:gui
echo.
echo Iniciando GUI Desktop...
python bin\app_desktop_full.py
goto end

:cli
echo.
echo Iniciando JARVIS CLI...
echo (Escribe 'exit' para salir)
python bin\jarvis_cli.py
goto end

:test1
echo.
echo Ejecutando Test JARVIS Core...
python test_jarvis_flow.py
pause
goto end

:test2
echo.
echo Ejecutando Test Elasticsearch Features...
python test_elasticsearch_features.py
pause
goto end

:docs
echo.
echo Abriendo documentacion...
start docs\INICIO_RAPIDO.md
goto end

:shortcut
echo.
echo Recreando acceso directo...
powershell -ExecutionPolicy Bypass -File "tools\create_shortcut.ps1"
echo.
echo Acceso directo creado en: D:\Users\cra\Desktop\RAG System.lnk
pause
goto end

:invalid
echo.
echo Opcion invalida. Intenta de nuevo.
pause
goto start

:end
