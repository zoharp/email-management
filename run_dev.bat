@echo off
REM Orcanos Mail - development runner.
REM   run_dev.bat          demo mode: synthetic mailbox, rebuilt at every start (safe, no Google needed)
REM   run_dev.bat live     your scanned mailbox (backend\data\mail.db, built by scan.bat). Needs APP_ACCESS_KEY.
REM Ports 8040 / 3040 - deliberately not 8000 (Orcanos QMS), 8010/3010 (traceability-matrix), 8030 (Release Console), 3000.
REM The frontend listens on your network, so you can open it on your phone (same Wi-Fi).
setlocal
cd /d "%~dp0"
set BACKEND_PORT=8040
set FRONTEND_PORT=3040
set GMAIL_MODE=fake
if /I "%~1"=="live" set GMAIL_MODE=live
if "%GMAIL_MODE%"=="live" if "%APP_ACCESS_KEY%"=="" (
  echo Live mode serves your real mail. Set an access key first, e.g.:
  echo   set APP_ACCESS_KEY=choose-a-long-secret
  exit /b 1
)

echo Stopping anything on ports %BACKEND_PORT% / %FRONTEND_PORT%...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%BACKEND_PORT% " ^| findstr "LISTENING"') do if not "%%a"=="0" taskkill /PID %%a /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%FRONTEND_PORT% " ^| findstr "LISTENING"') do if not "%%a"=="0" taskkill /PID %%a /F >nul 2>&1
ping -n 2 127.0.0.1 >nul

if not exist backend\.venv (
  echo Creating Python environment...
  python -m venv backend\.venv || exit /b 1
)
backend\.venv\Scripts\python -m pip install -q -r backend\requirements.txt || exit /b 1
if not exist frontend\node_modules ( pushd frontend & call npm install & popd )

echo Starting backend (%GMAIL_MODE% mode) on http://127.0.0.1:%BACKEND_PORT%
start "Orcanos Mail backend" cmd /k "cd /d %~dp0backend && set "GMAIL_MODE=%GMAIL_MODE%" && .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port %BACKEND_PORT% --reload"
echo Starting frontend on http://localhost:%FRONTEND_PORT%
start "Orcanos Mail frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo  Computer:  http://localhost:%FRONTEND_PORT%
for /f "tokens=2 delims=:" %%i in ('ipconfig ^| findstr /R /C:"IPv4.*192\.168\." /C:"IPv4.*10\."') do echo  Phone:     http:/%%i:%FRONTEND_PORT%   (same Wi-Fi)
echo.
ping -n 4 127.0.0.1 >nul
start "" http://localhost:%FRONTEND_PORT%
