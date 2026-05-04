@echo off
chcp 65001 >nul
echo.
echo ================================================
echo   JARVIS - Gmail Cleaner (1-Click)
echo ================================================
echo.
echo Este script limpiará SPAM y PAPELERA de tus cuentas Gmail
echo.
echo Presiona cualquier tecla para continuar...
pause >nul

python jarvis_gmail_simple.py

echo.
echo Presiona cualquier tecla para salir...
pause >nul
