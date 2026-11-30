@echo off
REM Orcanos Mail - development runner.
REM   run_dev.bat          your scanned mailbox (backend\data\mail.db, built by scan.bat) - sign in with Google.
REM                        Falls back to demo if nothing has been scanned yet.
REM   run_dev.bat demo     demo mode: synthetic mailbox, rebuilt at every start (safe, no Google needed)
REM Ports 8040 / 3040 - deliberately not 8000 (Orcanos QMS), 8010/3010 (traceability-matrix), 8030 (Release Console), 3000.
REM The frontend listens on your network, so you can open it on your phone (same Wi-Fi).
setlocal
cd /d "%~dp0"
set BACKEND_PORT=8040
set FRONTEND_PORT=3040
REM Claude key for AI briefs and the AI wizard: one line in backend\secrets\anthropic_key.txt (git-ignored, never in this file).
if exist backend\secrets\anthropic_key.txt set /p ANTHROPIC_API_KEY=<backend\secrets\anthropic_key.txt
set GMAIL_MODE=fake
if exist backend\data\mail.db set GMAIL_MODE=live
if /I "%~1"=="live" set GMAIL_MODE=live
if /I "%~1"=="demo" set GMAIL_MODE=fake
if "%GMAIL_MODE%"=="live" if not exist backend\secrets\client_secret.json if "%APP_ACCESS_KEY%"=="" (
  echo Your mailbox needs Google sign-in: backend\secrets\client_secret.json is missing. See design\GOOGLE_SETUP.md.
  pause
  exit /b 1
)

echo Stopping anything on ports %BACKEND_PORT% / %FRONTEND_PORT%...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%BACKEND_PORT% " ^| findstr "LISTENING"') do if not "%%a"=="0" taskkill /PID %%a /T /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%FRONTEND_PORT% " ^| findstr "LISTENING"') do if not "%%a"=="0" taskkill /PID %%a /T /F >nul 2>&1
ping -n 2 127.0.0.1 >nul

if not exist backend\.venv (
  echo Creating Python environment...
  python -m venv backend\.venv || exit /b 1
)
backend\.venv\Scripts\python -m pip install -q -r backend\requirements.txt || exit /b 1
if not exist frontend\node_modules ( pushd frontend & call npm install & popd )

echo Starting backend (%GMAIL_MODE% mode) on http://127.0.0.1:%BACKEND_PORT%
start "Orcanos Mail backend" cmd /k "cd /d %~dp0backend && set "GMAIL_MODE=%GMAIL_MODE%" && .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port %BACKEND_PORT% --reload --reload-dir app"
echo Starting frontend on http://localhost:%FRONTEND_PORT%
start "Orcanos Mail frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo  Computer:  http://localhost:%FRONTEND_PORT%
for /f "tokens=2 delims=:" %%i in ('ipconfig ^| findstr /R /C:"IPv4.*192\.168\." /C:"IPv4.*10\."') do echo  Phone:     http:/%%i:%FRONTEND_PORT%   (same Wi-Fi)
echo.
ping -n 4 127.0.0.1 >nul
start "" http://localhost:%FRONTEND_PORT%
