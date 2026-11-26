@echo off
title Cutter Studio
cd /d "%~dp0"
set PYTHONUTF8=1
set STUDIO_WRAPPER=1
set STUDIO_UPDATED=
set STUDIO_NO_BROWSER=
echo.
echo   Cutter Studio startet. Gleich oeffnet sich dein Browser.
echo   Dieses schwarze Fenster bitte OFFEN lassen, solange du schneidest.
echo   Zum Beenden schliesst du es einfach.
echo.
:start
if exist ".venv312\Scripts\python.exe" (
  ".venv312\Scripts\python.exe" scripts\studio_server.py %*
) else (
  python scripts\studio_server.py %*
)
if %errorlevel%==75 (
  set STUDIO_UPDATED=1
  set STUDIO_NO_BROWSER=1
  goto start
)
if %errorlevel%==76 (
  set STUDIO_UPDATED=1
  goto start
)
echo.
echo   Das Studio ist beendet. Steht oben eine Fehlermeldung, kopiere sie in Claude Code und frag, was sie bedeutet.
pause
