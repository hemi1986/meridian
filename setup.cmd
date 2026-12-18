@echo off
setlocal
pushd "%~dp0"
where uv.exe >nul 2>nul
if errorlevel 1 (
  echo Install uv or create a Python 3.12 environment from requirements.txt. 1>&2
  popd
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" uv venv --python 3.12 .venv
if errorlevel 1 goto failed
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
if errorlevel 1 goto failed
call studio.cmd doctor
if errorlevel 1 goto failed
popd
exit /b 0
:failed
popd
exit /b 1
