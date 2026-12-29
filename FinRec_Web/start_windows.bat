@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Preparing FinRec for the first start. This takes a minute or two.
  py -3 -m venv .venv 2>nul || python -m venv .venv
  if errorlevel 1 (echo Python 3.10 or newer is needed: https://www.python.org/downloads/ & pause & exit /b 1)
)
.venv\Scripts\python -c "import fastapi, uvicorn, pandas" 2>nul || .venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
pause
