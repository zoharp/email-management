@echo off
REM Read-only scan of your Gmail into backend\data\mail.db, then an insights report.
REM   scan.bat                          update: only what changed since the last scan (new mail, replies, archived,
REM                                     labels). First time: Sep 1, 2026 to today (default - user, 2026-11-28)
REM   scan.bat 2026-10-01               from that day to today
REM   scan.bat year 2026                the whole year
REM Resumes by itself: conversations already saved are not fetched again (add --fresh in the python line to re-read).
REM Uses Google's READ-ONLY permission (gmail.readonly): nothing can be labeled, trashed, drafted or sent.
REM First run opens a browser to sign in. Needs backend\secrets\client_secret.json (design\GOOGLE_SETUP.md).
setlocal
cd /d "%~dp0backend"
if not exist .venv ( python -m venv .venv || goto :end )
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || goto :end
if /I "%~1"=="year" (
  .venv\Scripts\python -m app.scan --year %~2
) else if "%~1"=="" (
  .venv\Scripts\python -m app.scan --update --since 2026-09-01
) else (
  .venv\Scripts\python -m app.scan --since %~1
)
echo.
echo Next: double-click run_dev.bat (or refresh the app page if it is already open).
:end
echo.
pause
