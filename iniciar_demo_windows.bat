@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Instale Python 3.9 o posterior con el lanzador py.
  exit /b 1
)
py -3 app_zmvm_anual/server.py --demo --open
