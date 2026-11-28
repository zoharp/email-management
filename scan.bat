@echo off
REM Read-only scan of your Gmail into backend\data\mail.db, then an insights report.
REM   scan.bat                 this year
REM   scan.bat 2026            a given year
REM   scan.bat 2026 other@me.com,alias@me.com   extra addresses that are also "you"
REM Uses Google's READ-ONLY permission (gmail.readonly): nothing can be labeled, trashed, drafted or sent.
REM First run opens a browser to sign in. Needs backend\secrets\client_secret.json (design\GOOGLE_SETUP.md).
setlocal
cd /d "%~dp0backend"
if not exist .venv ( python -m venv .venv || exit /b 1 )
.venv\Scripts\python -m pip install -q -r requirements.txt || exit /b 1
set YEAR=%~1
if "%YEAR%"=="" for /f %%y in ('powershell -NoProfile -Command "(Get-Date).Year"') do set YEAR=%%y
.venv\Scripts\python -m app.scan --year %YEAR% --also "%~2"
echo.
echo Open the app with:  run_dev.bat live   (after: set APP_ACCESS_KEY=...)
