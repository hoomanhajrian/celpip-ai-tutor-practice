@echo off
rem Start CELPIP AI Tutor Practice on Windows at http://127.0.0.1:8000 (another port: CELPIP_PORT in .env).
rem It always listens on this computer only (127.0.0.1): the app has no login, so it must not be on a network.
rem Not tested on Windows yet: please report problems (see CONTRIBUTING.md).
setlocal
cd /d "%~dp0"

rem First run: the guided setup (it checks what's needed and asks before installing anything).
if not exist ".venv\installed-requirements.txt" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -NoStart
  if errorlevel 1 (
    pause
    exit /b 1
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo First run: creating the virtual environment ^(Python 3.11 or newer is needed^)...
  py -3 -m venv .venv 2>nul || python -m venv .venv
  if not exist ".venv\Scripts\python.exe" (
    echo Couldn't create the virtual environment. Install Python 3.11 or newer from python.org, then try again.
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install -q --upgrade pip
)

rem Install the dependencies on the first run, and again whenever requirements.txt changes (after an update).
fc /b requirements.txt ".venv\installed-requirements.txt" >nul 2>&1
if errorlevel 1 (
  echo Installing dependencies... ^(a few minutes the first time^)
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt && copy /y requirements.txt ".venv\installed-requirements.txt" >nul
)

if not exist ".env" copy ".env.example" ".env" >nul
if not exist "data\models\kokoro" echo The speech models aren't downloaded yet: the app shows a Download button (or run install.ps1).

rem The port: CELPIP_PORT from the environment, else from .env, else 8000.
if "%CELPIP_PORT%"=="" for /f "tokens=2 delims==" %%p in ('findstr /b /r "CELPIP_PORT=[0-9][0-9]*" ".env"') do set "CELPIP_PORT=%%p"
if "%CELPIP_PORT%"=="" set "CELPIP_PORT=8000"
echo CELPIP AI Tutor Practice running at http://127.0.0.1:%CELPIP_PORT%  ^(only reachable from this computer^)
echo Your browser opens in a few seconds. Keep this window open while you practise; close it to stop the app.
rem Open the browser once the server has had a few seconds to start.
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 5; Start-Process 'http://127.0.0.1:%CELPIP_PORT%'"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port %CELPIP_PORT%
if errorlevel 1 pause
endlocal
