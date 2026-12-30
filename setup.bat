@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -B -X utf8 -c "import torch, sklearn_crfsuite, uvicorn; from backend.app import app,registry; assert len(registry)==20 and torch.version.cuda is None"
if errorlevel 1 goto fail
echo OK> .venv\demo-ready
echo Installation terminee. Lancez start.bat.
exit /b 0
:fail
echo Installation incomplete. Verifiez Python 3.12 x64, Internet et les messages ci-dessus.
pause
exit /b 1
