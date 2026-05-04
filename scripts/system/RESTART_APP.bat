@echo off
REM Script para reiniciar la app limpiamente

echo Matando procesos Python...
taskkill /F /IM python.exe /T 2>nul

echo Esperando 2 segundos...
timeout /t 2 /nobreak > nul

echo Limpiando cache de Python...
del /S /Q __pycache__ 2>nul
del /S /Q *.pyc 2>nul

echo.
echo ✅ Procesos cerrados y cache limpiado
echo.
echo Ahora ejecuta: python app_desktop_full.py
pause
