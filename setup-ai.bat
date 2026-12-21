@echo off
setlocal
title Keryx Node Sentinel - optional AI setup
echo.
echo  Optional: local AI for the Sentinel diagnosis ("Explain with AI").
echo  This installs Ollama (https://ollama.com) and downloads one model (about 5 GB).
echo  The Sentinel works fine without it.
echo.
set MODEL=qwen3:8b
set /p MODEL=Model to download [qwen3:8b - press Enter, or type e.g. qwen3:4b for a smaller one]: 
if "%MODEL%"=="" set MODEL=qwen3:8b
echo.
where ollama >nul 2>nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
    set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Ollama"
  ) else (
    echo Installing Ollama with winget...
    winget install -e --id Ollama.Ollama
    if errorlevel 1 (
      echo.
      echo winget failed. Please install Ollama manually from https://ollama.com/download and run this file again.
      pause
      exit /b 1
    )
    set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Ollama"
  )
)
echo.
echo Downloading model %MODEL% ...
ollama pull %MODEL%
if errorlevel 1 (
  echo.
  echo Download failed. Make sure Ollama is running ^(start "Ollama" from the Start menu^) and try again.
  pause
  exit /b 1
)
echo.
echo Done. In the Sentinel open SETTINGS and INFO, "AI requests and diagnosis", and set Model to: %MODEL%
echo Then use "Explain with AI" on the SETTINGS ^& INFO tab.
echo.
echo Tip: a model on the mining GPU can lower your hashrate. If that happens, run Ollama on the CPU
echo ^(set environment variable CUDA_VISIBLE_DEVICES=-1 before starting Ollama^) or on another PC.
pause
