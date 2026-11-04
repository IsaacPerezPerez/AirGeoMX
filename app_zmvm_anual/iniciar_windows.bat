@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 goto error
where py >nul 2>nul
if errorlevel 1 (
  echo No se encontro el lanzador de Python "py". Instale Python 3.9 o posterior.
  goto error
)
if not exist "mediciones_2023.sqlite" (
  echo Preparando el indice local a partir de la base anual verificada...
  py -3 preparar_indice.py
  if errorlevel 1 goto error
)
echo Abriendo AirGeoMX anual en http://127.0.0.1:8766
py -3 server.py --port 8766 --open
if errorlevel 1 goto error
exit /b 0
:error
echo.
echo No se pudo iniciar AirGeoMX anual. Revise el mensaje anterior.
pause
exit /b 1
