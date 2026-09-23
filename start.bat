@echo off
setlocal
cd /d "%~dp0"
title Voiceover Studio

echo.
echo   Voiceover Studio
echo   ----------------
echo.

rem ---- find a Python to build the environment with -----------------------
set "PYCMD="
py -3 --version >nul 2>&1 && set "PYCMD=py -3"
if not defined PYCMD (
  python --version >nul 2>&1 && set "PYCMD=python"
)
if not defined PYCMD (
  echo   Python is not installed.
  echo.
  echo   Install it, then double-click this file again:
  echo     1. Open the Microsoft Store and search for "Python 3.12", or
  echo     2. Download it from https://www.python.org/downloads/
  echo        and TICK "Add python.exe to PATH" on the first screen.
  echo.
  pause
  exit /b 1
)

rem ---- create the environment the first time -----------------------------
set "VPY=.venv\Scripts\python.exe"
if not exist "%VPY%" (
  echo   First run: setting up. This takes a minute, once.
  %PYCMD% -m venv .venv
  if errorlevel 1 (
    echo.
    echo   Could not create the Python environment.
    pause
    exit /b 1
  )
)

rem ---- install packages only if something is missing ---------------------
"%VPY%" -c "import fastapi, uvicorn, edge_tts, multipart" >nul 2>&1
if errorlevel 1 (
  echo   Installing the bits it needs...
  "%VPY%" -m pip install --upgrade pip --quiet
  "%VPY%" -m pip install -r requirements.txt --quiet
  if errorlevel 1 (
    echo.
    echo   Could not install the required packages.
    echo   Check that you are online, then try again.
    pause
    exit /b 1
  )
)

rem ---- warn about ffmpeg, but still start ---------------------------------
where ffmpeg >nul 2>&1
if errorlevel 1 (
  if not exist "%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*" (
    echo.
    echo   NOTE: ffmpeg was not found. Speech will generate but cannot be
    echo   joined into an mp3. Install it by running this in PowerShell:
    echo.
    echo       winget install --id Gyan.FFmpeg -e
    echo.
    echo   Then close this window and start the app again.
    echo.
  )
)

echo   Starting. This takes a few seconds.
echo   Your browser opens by itself once the server is actually ready,
echo   and the exact address is printed just below.
echo.

set VOICEOVER_OPEN=1
"%VPY%" app.py
set "RC=%ERRORLEVEL%"

echo.
if not "%RC%"=="0" (
  echo   ---------------------------------------------------------------
  echo   The app stopped because of an error. Exit code: %RC%
  echo   Whatever is printed above this line explains why.
  echo   ---------------------------------------------------------------
) else (
  echo   The app has stopped.
)
echo.
echo   This window is staying open so you can read the message above.
pause
exit /b %RC%
