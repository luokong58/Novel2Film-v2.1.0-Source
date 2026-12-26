@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run setup.cmd first.
  exit /b 1
)
if not exist "frontend\dist\index.html" (
  echo Run setup.cmd first.
  exit /b 1
)
cd backend
".venv\Scripts\python.exe" -m app.launcher %*
exit /b %errorlevel%
