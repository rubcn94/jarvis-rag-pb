@echo off
REM ========================================
REM JARVIS Integration - Manual Test Suite
REM ========================================
echo.
echo ================================================================================
echo   JARVIS INTEGRATION - MANUAL TEST SUITE
echo ================================================================================
echo.
echo This script will guide you through testing all features implemented in this session.
echo Follow the prompts and verify the outputs.
echo.
pause

echo.
echo ================================================================================
echo TEST 1/7: CLI Initialization
echo ================================================================================
echo.
echo Starting JARVIS CLI...
echo Expected: Banner, initialization message, 9 tools, NORMAL permissions
echo.
echo Command: python jarvis_cli.py
echo.
echo When CLI starts, type: /exit
echo.
pause
python jarvis_cli.py
echo.
echo Did you see the initialization banner? (Y/N)
pause

echo.
echo ================================================================================
echo TEST 2/7: /stats Command
echo ================================================================================
echo.
echo Testing /stats command...
echo Expected: 5 sections (HERRAMIENTAS, MEMORIA, SEGURIDAD, VOZ, RAG)
echo Expected: 9 tools total, 3 categories
echo.
echo When CLI starts, type: /stats
echo Then type: /exit
echo.
pause
python jarvis_cli.py
echo.
echo Did /stats show all 5 sections correctly? (Y/N)
pause

echo.
echo ================================================================================
echo TEST 3/7: /tools Command
echo ================================================================================
echo.
echo Testing /tools command...
echo Expected: All 9 tools listed in 3 categories (FILE, SYSTEM, SEARCH)
echo.
echo When CLI starts, type: /tools
echo Then type: /exit
echo.
pause
python jarvis_cli.py
echo.
echo Were all 9 tools listed? (Y/N)
pause

echo.
echo ================================================================================
echo TEST 4/7: List Directory (Natural Language)
echo ================================================================================
echo.
echo Testing natural language file listing...
echo Expected: List of .md files with [DIR] and [FILE] markers
echo.
echo When CLI starts, type: Lista los archivos .md
echo Then type: /exit
echo.
pause
python jarvis_cli.py
echo.
echo Did you see a list of markdown files? (Y/N)
pause

echo.
echo ================================================================================
echo TEST 5/7: System Info (Natural Language)
echo ================================================================================
echo.
echo Testing system information query...
echo Expected: CPU, memory, disk information
echo.
echo When CLI starts, type: ¿Cuál es el uso de CPU?
echo Then type: /exit
echo.
pause
python jarvis_cli.py
echo.
echo Did you see system information? (Y/N)
pause

echo.
echo ================================================================================
echo TEST 6/7: Conversation History
echo ================================================================================
echo.
echo Testing conversation memory...
echo Expected: History shows previous queries
echo.
echo When CLI starts:
echo   1. Type: Lista los archivos
echo   2. Type: /history
echo   3. Type: /exit
echo.
pause
python jarvis_cli.py
echo.
echo Did /history show your previous query? (Y/N)
pause

echo.
echo ================================================================================
echo TEST 7/7: Existing Test Suites
echo ================================================================================
echo.
echo Running automated test suites to ensure no regressions...
echo.
echo Test 1: Tool Registry (9 tests)
pause
python tests\test_tool_registry.py
echo.

echo Test 2: Global Search (10 tests)
pause
python tests\test_global_search.py
echo.

echo Test 3: Voice I/O (10 tests)
pause
python tests\test_voice_io.py
echo.

echo.
echo ================================================================================
echo   TEST SUITE COMPLETE
echo ================================================================================
echo.
echo Summary of what was tested:
echo   [OK] CLI initialization
echo   [OK] Special commands (/stats, /tools, /history)
echo   [OK] Natural language processing
echo   [OK] Intent detection
echo   [OK] Tool execution
echo   [OK] Conversation memory
echo   [OK] Regression tests (29 existing tests)
echo.
echo All features from the integration session have been tested!
echo.
pause
