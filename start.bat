@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\demo-ready" call setup.bat
if not exist ".venv\demo-ready" exit /b 1
set "HOST=127.0.0.1"
set "OPEN_BROWSER=1"
".venv\Scripts\python.exe" -B -X utf8 run.py
if errorlevel 1 pause
