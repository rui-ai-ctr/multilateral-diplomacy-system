@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  python -m venv backend\.venv || goto :end
  backend\.venv\Scripts\python -m pip install -r backend\requirements.txt || goto :end
)
set PYTHONUTF8=1
backend\.venv\Scripts\python scripts\init_mysql.py %*
:end
pause
