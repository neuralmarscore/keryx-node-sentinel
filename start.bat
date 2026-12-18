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
echo Starting Keryx Node Sentinel - it opens in its own window. Keep THIS window open; closing it stops the Sentinel
echo (and with it the history recording and alerts). Set KERYX_BROWSER_TAB=1 to open a normal browser tab instead.
set "TABARG="
if "%KERYX_BROWSER_TAB%"=="1" set "TABARG=-Tab"
rem HTTPS gateway for phones and other PCs in the home network (https://<this PC>:8443)
start "" /b python -m sentinel.lan_https
start "" /min powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0open_window.ps1" %TABARG%
python -m streamlit run app.py --server.headless true --server.port 8501
pause
