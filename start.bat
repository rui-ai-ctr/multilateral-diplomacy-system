@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Creating Python environment...
  python -m venv backend\.venv || goto :fail
  backend\.venv\Scripts\python -m pip install -r backend\requirements.txt || goto :fail
)
if not exist "frontend\dist\index.html" (
  echo Building pages...
  pushd frontend
  call npm install || goto :fail
  call npm run build || goto :fail
  popd
)
echo.
echo   http://127.0.0.1:8000
echo   Press Ctrl+C to stop.
echo.
start "" /min cmd /c "timeout /t 4 /nobreak >nul & start http://127.0.0.1:8000"
cd backend
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
:fail
pause
