@echo off
REM All automated tests: backend (pytest) + browser smoke test (Playwright, phone + desktop) on a fresh demo server.
REM Uses port 8049 so it never touches a running dev server. Exit code 0 only if everything passed.
setlocal
cd /d "%~dp0"
set FAILED=0
set ANTHROPIC_API_KEY=
echo === [1/3] Backend tests ===
pushd backend
.venv\Scripts\python -m pytest || set FAILED=1
popd
echo === [2/3] Build frontend ===
pushd frontend
call npx vite build --logLevel warn || set FAILED=1
popd
echo === [3/3] Browser smoke test (phone + desktop) ===
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8049 " ^| findstr "LISTENING"') do if not "%%a"=="0" taskkill /PID %%a /F >nul 2>&1
start "om-test-backend" /min cmd /c "cd /d %~dp0backend && set GMAIL_MODE=fake&& .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8049"
ping -n 6 127.0.0.1 >nul
pushd frontend
set APP_URL=http://127.0.0.1:8049
node e2e\smoke.mjs || set FAILED=1
popd
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8049 " ^| findstr "LISTENING"') do if not "%%a"=="0" taskkill /PID %%a /F >nul 2>&1
echo.
if "%FAILED%"=="0" ( echo ALL TESTS PASSED ) else ( echo SOME TESTS FAILED )
exit /b %FAILED%
