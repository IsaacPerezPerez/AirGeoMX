@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 goto error
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" goto detect_python
goto check_env

:detect_python
set "BASE_PYTHON="
set "USE_PY_LAUNCHER="
where py >nul 2>nul
if not errorlevel 1 (
  py -3.11 -c "import sys; assert sys.version_info[:3] == (3,11,9)" >nul 2>nul
  if not errorlevel 1 set "USE_PY_LAUNCHER=1"
)
if defined USE_PY_LAUNCHER goto create_env
if exist "%LocalAppData%\Programs\Python\Python311\python.exe" (
  set "BASE_PYTHON=%LocalAppData%\Programs\Python\Python311\python.exe"
  "%LocalAppData%\Programs\Python\Python311\python.exe" -c "import sys; assert sys.version_info[:3] == (3,11,9)" >nul 2>nul
  if not errorlevel 1 goto create_env
  set "BASE_PYTHON="
)
for %%I in (python.exe) do if not "%%~$PATH:I"=="" set "BASE_PYTHON=%%~$PATH:I"
if defined BASE_PYTHON (
  "%BASE_PYTHON%" -c "import sys; assert sys.version_info[:3] == (3,11,9)" >nul 2>nul
  if not errorlevel 1 goto create_env
  set "BASE_PYTHON="
)
goto no_python

:create_env
echo Preparando el entorno local Python 3.11 con paquetes congelados...
if defined USE_PY_LAUNCHER (
  py -3.11 -m venv .venv
) else (
  "%BASE_PYTHON%" -m venv .venv
)
if errorlevel 1 goto error
dir /b "wheelhouse\*.whl" >nul 2>nul
if errorlevel 1 (
  echo Falta wheelhouse. Consulte requirements.txt y README.md para preparar las dependencias.
  goto error
)
"%PYTHON%" -m pip install --no-index --find-links "%~dp0wheelhouse" -r requirements.txt
if errorlevel 1 goto error

:check_env
"%PYTHON%" -c "import sys,numpy,pandas,sklearn,joblib; assert sys.version_info[:3] == (3,11,9); assert sklearn.__version__ == '1.9.1'; print('Python local y modelos: compatibles')"
if errorlevel 1 (
  echo El entorno no coincide con las versiones requeridas; se reinstalara desde wheelhouse.
  "%PYTHON%" -m pip install --no-index --find-links "%~dp0wheelhouse" -r requirements.txt
  if errorlevel 1 goto error
  "%PYTHON%" -c "import sys,numpy,pandas,sklearn,joblib; assert sys.version_info[:3] == (3,11,9); assert sklearn.__version__ == '1.9.1'"
  if errorlevel 1 goto error
)
"%PYTHON%" --version
if errorlevel 1 goto error
if not exist "mediciones_2023.sqlite" (
  echo Falta el indice anual local mediciones_2023.sqlite.
  echo El lanzador no reconstruye bases ni indices automaticamente.
  goto error
)
if not exist "..\desarrollo_modelo_particulas_2022_2023_2026-12-10\datos\rama_2023_externo.csv" (
  echo Falta la base preparada RAMA 2023 de la integracion experimental.
  goto error
)
echo Abriendo AirGeoMX en http://127.0.0.1:8766
"%PYTHON%" -B server.py --port 8766 --open
if errorlevel 1 goto error
exit /b 0
:no_python
echo No se encontro Python 3.11.9 mediante py ni en la ruta de instalacion local.
echo Instale Python 3.11.9 o ajuste BASE_PYTHON y vuelva a iniciar.
goto error
:error
echo.
echo No se pudo iniciar AirGeoMX. Revise el mensaje anterior.
pause
exit /b 1
