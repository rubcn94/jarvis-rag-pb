@echo off
REM ============================================================================
REM JARVIS Desktop - Auto-installer and Launcher
REM Installs all required dependencies on first run
REM ============================================================================

setlocal EnableDelayedExpansion

echo ========================================
echo JARVIS Desktop Launcher
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation
    pause
    exit /b 1
)

echo [OK] Python found
python --version

REM Check if this is first run (marker file doesn't exist)
if not exist ".dependencies_installed" (
    echo.
    echo ========================================
    echo First run detected - Installing dependencies
    echo This may take 5-10 minutes...
    echo ========================================
    echo.

    REM Upgrade pip first
    echo [1/4] Upgrading pip...
    python -m pip install --upgrade pip
    if errorlevel 1 (
        echo [WARNING] Failed to upgrade pip, continuing anyway...
    )

    REM Install core dependencies (fast)
    echo.
    echo [2/4] Installing core dependencies...
    python -m pip install PyQt6 numpy requests click tqdm rich
    if errorlevel 1 (
        echo [ERROR] Failed to install core dependencies!
        pause
        exit /b 1
    )

    REM Install RAG and ML dependencies
    echo.
    echo [3/4] Installing RAG and ML dependencies...
    python -m pip install sentence-transformers faiss-cpu tiktoken rank-bm25 PyPDF2 beautifulsoup4 python-magic-bin openai anthropic
    if errorlevel 1 (
        echo [ERROR] Failed to install RAG dependencies!
        pause
        exit /b 1
    )

    REM Install voice I/O (optional but recommended)
    echo.
    echo [4/4] Installing voice I/O (optional)...
    python -m pip install SpeechRecognition sounddevice pyttsx3
    if errorlevel 1 (
        echo [WARNING] Failed to install voice I/O (optional), continuing...
    )

    REM Try to install Whisper (may take longer)
    echo.
    echo [OPTIONAL] Installing Whisper for offline voice recognition...
    echo (This may take a few minutes)
    python -m pip install openai-whisper
    if errorlevel 1 (
        echo [WARNING] Failed to install Whisper (optional), continuing...
    )

    REM Try to install advanced features (optional)
    echo.
    echo [OPTIONAL] Installing advanced features...
    python -m pip install FlagEmbedding qdrant-client httpx groq fastapi uvicorn
    if errorlevel 1 (
        echo [WARNING] Failed to install advanced features (optional), continuing...
    )

    REM Create marker file
    echo Installation completed successfully > .dependencies_installed
    echo %date% %time% >> .dependencies_installed

    echo.
    echo ========================================
    echo Installation completed!
    echo ========================================
    echo.
) else (
    echo [OK] Dependencies already installed
    echo     (Delete .dependencies_installed to reinstall)
    echo.
)

REM Launch the desktop application
echo ========================================
echo Launching JARVIS Desktop...
echo ========================================
echo.

python app_desktop_full.py

REM Check exit code
if errorlevel 1 (
    echo.
    echo ========================================
    echo [ERROR] Application crashed
    echo ========================================
    echo.
    echo Common issues:
    echo - Missing dependencies: Delete .dependencies_installed and run again
    echo - Python version: Requires Python 3.11+
    echo - PyQt6 not installed: pip install PyQt6
    echo.
    pause
    exit /b 1
) else (
    echo.
    echo Application closed successfully
    pause
)

endlocal
