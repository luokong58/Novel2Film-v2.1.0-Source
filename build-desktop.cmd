@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
    py -3.12 -m venv "backend\.venv" || exit /b 1
)
set "PY=backend\.venv\Scripts\python.exe"
"%PY%" -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" || exit /b 1
"%PY%" -m pip install -e ".\backend[desktop,test]" || exit /b 1
"%PY%" -m pip check || exit /b 1
call npm.cmd --prefix frontend ci --no-fund --no-audit || exit /b 1
call npm.cmd --prefix frontend run build || exit /b 1
"%PY%" -m PyInstaller --noconfirm Novel2Film.spec || exit /b 1
"%PY%" desktop\media.py || exit /b 1
"%PY%" desktop\release.py || exit /b 1
echo Desktop package created in dist.
