@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo First setup requires Python 3.11 and internet access.
  py -3.11 -m venv .venv
  if errorlevel 1 goto failed
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
.venv\Scripts\python.exe server.py
goto end
:failed
echo Setup failed. See README.md for requirements and manual setup.
pause
:end
