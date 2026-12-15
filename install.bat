@echo off
setlocal
title Keryx Node Sentinel - installer
set "SRC=%~dp0"
if "%SRC:~-1%"=="\" set "SRC=%SRC:~0,-1%"
echo.
echo  Keryx Node Sentinel - one-time setup
echo  ------------------------------------
echo  1. you choose the install folder
echo  2. checks for Python, installs it with winget if missing
echo  3. creates a private environment and installs the required packages
echo  4. puts a "Keryx Node Sentinel" shortcut on your desktop
echo.
echo  Privacy: everything runs on your computer, no account, no telemetry, no private keys.
echo  The Sentinel looks up the KRX price, Keryx network data, your wallet balance and new
echo  releases online. Each can be switched off in its start menu. Details: PRIVACY.md
echo.

rem ---- 1. install folder ----
set "TARGET=%SRC%"
echo Install folder:  %SRC%
set /p "TARGET=Press Enter to use this folder, type another path, or type ? to browse: "
if not "%TARGET%"=="?" goto target_chosen
set "TARGET=%SRC%"
for /f "usebackq delims=" %%F in (`powershell -NoProfile -ExecutionPolicy Bypass -File "%SRC%\pick_folder.ps1"`) do set "TARGET=%%F"
:target_chosen
set "TARGET=%TARGET:"=%"
if "%TARGET:~-1%"=="\" set "TARGET=%TARGET:~0,-1%"
if /i "%TARGET%"=="%SRC%" goto target_ready
if not exist "%TARGET%" mkdir "%TARGET%"
if not exist "%TARGET%" goto target_failed
echo Copying files to "%TARGET%" ...
robocopy "%SRC%" "%TARGET%" /E /XD venv __pycache__ .git /XF sentinel_state.json keryx_data.db /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto target_failed
goto target_ready
:target_failed
echo.
echo Could not create or fill the folder "%TARGET%". Choose another folder and run this file again.
pause
exit /b 1
:target_ready
cd /d "%TARGET%"
echo Installing into: %CD%
echo.

rem ---- 2. Python ----
set "PY="
where python >nul 2>nul && python --version >nul 2>nul && set "PY=python"
if not defined PY py -3 --version >nul 2>nul && set "PY=py -3"
if defined PY goto have_python
echo Python was not found. Installing Python 3.12 with winget ...
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto python_failed
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY py -3 --version >nul 2>nul && set "PY=py -3"
if defined PY goto have_python
echo.
echo Python was installed, but this window cannot see it yet. Please close this window and run install.bat again.
pause
exit /b 1
:python_failed
echo.
echo Automatic install failed. Please install Python 3.10 or newer from https://www.python.org
echo and tick "Add python.exe to PATH", then run this file again.
pause
exit /b 1
:have_python
echo Using: %PY%

rem ---- 3. environment and packages ----
if exist venv goto have_venv
echo Creating the private environment ...
%PY% -m venv venv
if errorlevel 1 goto venv_failed
:have_venv
call venv\Scripts\activate.bat
echo Installing packages (this takes a minute) ...
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
if errorlevel 1 goto pip_failed

rem ---- 4. shortcut ----
echo Creating the desktop shortcut ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Keryx Node Sentinel.lnk'); $s.TargetPath=(Join-Path (Get-Location) 'start.bat'); $s.WorkingDirectory=(Get-Location).Path; $s.Save()" 2>nul

echo.
echo Done. Installed in: %CD%
echo Start the Sentinel with the desktop shortcut or by double-clicking start.bat there.
echo Optional AI explanations: run setup-ai.bat afterwards.
echo.
choice /m "Start the Sentinel now"
if errorlevel 2 exit /b 0
call start.bat
exit /b 0

:venv_failed
echo Could not create the environment.
pause
exit /b 1
:pip_failed
echo Package installation failed - check your internet connection.
pause
exit /b 1
