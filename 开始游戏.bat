@echo off
rem ============================================================
rem  Double-click this file to start the snake game.
rem  pythonw.exe is used so no black console window appears.
rem  Note: this file is kept ASCII-only on purpose.  Adding
rem  Chinese text or "chcp 65001" here breaks cmd's parsing.
rem ============================================================
cd /d "%~dp0"

set "GAME="
for %%f in ("%~dp0*.py") do if not defined GAME set "GAME=%%~ff"

if not defined GAME (
    echo Game script not found in this folder.
    pause
    exit /b 1
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%GAME%"
    exit /b
)

where py >nul 2>nul
if %errorlevel%==0 (
    start "" py "%GAME%"
    exit /b
)

start "" python "%GAME%"
