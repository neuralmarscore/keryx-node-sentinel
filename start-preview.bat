@echo off
rem Preview of the new dashboard (FastAPI). Runs next to the normal Sentinel, saves nothing.
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py -3
%PY% --version >nul 2>nul || (
  echo Python was not found. Install Python 3.10 or newer from https://www.python.org
  echo and tick "Add python.exe to PATH" in the installer.
  pause
  exit /b 1
)
if not exist venv (
  echo Creating a private Python environment, this happens once ...
  %PY% -m venv venv
)
call venv\Scripts\activate.bat
echo Installing what the preview needs ...
python -m pip install -q -r requirements.txt -r requirements-web.txt
python -m sentinel.web
pause
