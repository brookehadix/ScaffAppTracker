@echo off
setlocal
cd /d "%~dp0"
title Scaffold Request Tracker

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Python was not found on this computer.
  echo  Please install Python 3.10 or newer from https://www.python.org/downloads/
  echo  and tick "Add python.exe to PATH" during setup. Then run this file again.
  echo.
  pause
  exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Node.js was not found on this computer.
  echo  Please install the LTS version from https://nodejs.org/ and run this file again.
  echo.
  pause
  exit /b 1
)

if not exist .env copy .env.example .env >nul

if not exist .venv\Scripts\python.exe (
  echo Setting up Python environment - first run only...
  python -m venv .venv
  if errorlevel 1 (
    echo Could not create the Python environment.
    pause
    exit /b 1
  )
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo Could not install the Python packages. Check your internet connection and try again.
  pause
  exit /b 1
)

if not exist frontend\dist\index.html (
  echo Building the web page - first run only, this can take a few minutes...
  pushd frontend
  call npm install
  if errorlevel 1 goto buildfail
  call npm run build
  if errorlevel 1 goto buildfail
  popd
)

start "" cmd /c "timeout /t 3 /nobreak >nul & start http://localhost:8000"
echo.
echo Keep this window open while using the app. Close it when you are done.
echo.
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
pause
exit /b 0

:buildfail
popd
echo.
echo The web page could not be built. Check your internet connection and try again.
pause
exit /b 1
