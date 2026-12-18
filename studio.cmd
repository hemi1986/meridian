@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0studio.py" %*
) else (
  echo Run setup.cmd once in the studio directory. 1>&2
  exit /b 2
)
exit /b %errorlevel%
