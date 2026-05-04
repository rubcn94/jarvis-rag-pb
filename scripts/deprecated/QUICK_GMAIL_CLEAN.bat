@echo off
title Gmail Quick Clean
cls

echo ========================================
echo    Gmail Quick Clean - Spam + Trash
echo ========================================
echo.

cd /d "%~dp0"

echo [*] Executing quick clean on all accounts...
echo.

python -c "from jarvis.tools.builtin.gmail_cleaner_tool import GmailCleanerTool; tool = GmailCleanerTool(); result = tool.execute(operation='quick_clean'); print(result.data if result.success else result.error)"

echo.
echo ========================================
echo    Done!
echo ========================================
pause
