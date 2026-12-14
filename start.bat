@echo off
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
python -m pip install -q -r requirements.txt
echo Starting Keryx Node Sentinel - your browser opens at http://localhost:8501
python -m streamlit run app.py
pause
