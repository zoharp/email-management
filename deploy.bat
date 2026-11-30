@echo off
REM Release Orcanos Mail: all tests -> commit EVERYTHING -> push to GitHub -> (Fly.io, on hold).
REM Modelled on traceability-matrix deploy.bat. Nothing to type: the commit message comes from
REM release_notes.json ("Orcanos Mail <version> - <title>").
REM   deploy.bat            tests, commit, push
REM   deploy.bat --no-tests commit, push only
REM   deploy.bat --fly      also fly deploy (only once DEPLOYMENT.md one-time setup is done; local only for now)
REM Never run by Claude without the user's explicit go-ahead (project CLAUDE.md).
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PY=backend\.venv\Scripts\python

set VER=
set TITLE=
for /f "usebackq delims=" %%v in (`%PY% -c "import json;print(json.load(open('release_notes.json',encoding='utf-8'))[0]['version'])"`) do set VER=%%v
for /f "usebackq delims=" %%t in (`%PY% -c "import json;print(json.load(open('release_notes.json',encoding='utf-8'))[0]['title'])"`) do set TITLE=%%t
if "!VER!"=="" ( echo Could not read the version from release_notes.json - nothing done. & exit /b 1 )

echo ========================================
echo  RELEASE Orcanos Mail !VER!
echo ========================================
echo.

echo === [1/4] Version check ===
findstr /C:"\"version\": \"!VER!\"" frontend\package.json >nul || ( echo frontend\package.json is not !VER! - nothing done. & exit /b 1 )
findstr /C:"\"!VER!\"" backend\app\main.py >nul || ( echo backend\app\main.py VERSION is not !VER! - nothing done. & exit /b 1 )
echo   release_notes / package.json / main.py all !VER!
echo.

echo === [2/4] Tests ===
if /I "%~1"=="--no-tests" (
    echo   Skipped ^(--no-tests^).
) else (
    call "%~dp0run_tests.bat"
    if errorlevel 1 ( echo Tests failed - nothing committed or pushed. & exit /b 1 )
)
echo.

REM Commit and push are separate questions (traceability-matrix lesson): a clean tree may still
REM have unpushed commits, so ask git what is ahead instead of inferring it from this run.
echo === [3/4] Commit ^& push ===
git add -A
git status --short
git diff --cached --quiet
if errorlevel 1 (
    git commit -m "Orcanos Mail !VER! - !TITLE!"
    if errorlevel 1 ( echo Commit failed. & exit /b 1 )
) else (
    echo   Nothing to commit.
)
set AHEAD=
for /f %%c in ('git rev-list --count @{u}..HEAD 2^>NUL') do set AHEAD=%%c
if "!AHEAD!"=="" (
    echo   No upstream branch set - pushing to create it.
    git push -u origin HEAD
    if errorlevel 1 ( echo Push failed. & exit /b 1 )
) else if "!AHEAD!"=="0" (
    echo   Already up to date with origin - nothing to push.
) else (
    echo   !AHEAD! commit^(s^) ahead of origin - pushing.
    git push
    if errorlevel 1 ( echo Push failed. & exit /b 1 )
)
echo.

echo === [4/4] Fly.io ===
if /I not "%~1"=="--fly" if /I not "%~2"=="--fly" (
    echo   Skipped - local only for now ^(DEPLOYMENT.md^). Use deploy.bat --fly once Fly is set up.
    echo.
    echo Done: !VER! is on GitHub.
    exit /b 0
)
set PATH=%USERPROFILE%\.fly\bin;%PATH%
where flyctl >nul 2>&1 || ( echo flyctl not found. & exit /b 1 )
set APP=
for /f "tokens=2 delims== " %%a in ('findstr /B "app" fly.toml') do set APP=%%~a
flyctl deploy --remote-only || ( echo Fly deploy FAILED. & exit /b 1 )
powershell -NoProfile -Command "try { $r = Invoke-RestMethod https://!APP!.fly.dev/api/health; if ($r.version -ne '!VER!') { Write-Host 'Version mismatch:' $r.version; exit 1 } ; Write-Host 'Healthy:' $r.version } catch { Write-Host 'Health check failed'; exit 1 }" || exit /b 1
echo Done: !VER! on GitHub and https://!APP!.fly.dev
