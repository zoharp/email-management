@echo off
REM Deploy Orcanos Mail to Fly.io.  NOT SET UP YET - see DEPLOYMENT.md (one-time: fly apps create, volume, secrets).
REM Gates, like traceability-matrix: typed confirmation -> all tests -> build -> fly deploy -> health check.
REM Never run by Claude without the user's explicit go-ahead (project CLAUDE.md).
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PATH=%USERPROFILE%\.fly\bin;%PATH%

echo ========================================
echo  DEPLOY Orcanos Mail to Fly.io
echo ========================================
where flyctl >nul 2>&1 || ( echo flyctl not found. Install: https://fly.io/docs/flyctl/install/ & exit /b 1 )
if not exist fly.toml ( echo fly.toml missing. & exit /b 1 )
for /f "tokens=2 delims== " %%a in ('findstr /B "app" fly.toml') do set APP=%%~a
for /f "delims=" %%v in ('backend\.venv\Scripts\python -c "import json;print(json.load(open('release_notes.json'))[0]['version'])"') do set VER=%%v
echo  App: !APP!   Version: !VER!
echo.
set /p OK="Type DEPLOY to continue: "
if not "!OK!"=="DEPLOY" ( echo Nothing deployed. & exit /b 1 )

echo === [1/4] Tests ===
call run_tests.bat || ( echo Tests failed - nothing deployed. & exit /b 1 )

echo === [2/4] Release notes check ===
findstr /C:"\"!VER!\"" release_notes.json >nul || ( echo release_notes.json has no entry for !VER! & exit /b 1 )

echo === [3/4] fly deploy ===
flyctl deploy --remote-only || ( echo Deploy FAILED. & exit /b 1 )

echo === [4/4] Health check ===
powershell -NoProfile -Command "try { $r = Invoke-RestMethod https://!APP!.fly.dev/api/health; if ($r.version -ne '!VER!') { Write-Host 'Version mismatch:' $r.version; exit 1 } ; Write-Host 'Healthy:' $r.version } catch { Write-Host 'Health check failed'; exit 1 }" || exit /b 1
echo Done. https://!APP!.fly.dev
