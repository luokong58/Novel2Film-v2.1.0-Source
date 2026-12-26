@echo off
setlocal
cd /d "%~dp0"
python -c "import sys; assert sys.version_info[:2] == (3,12)" || goto :failure
node --version || goto :failure
call npm.cmd --version || goto :failure
if not exist "backend\.venv\Scripts\python.exe" (
  python -m venv "backend\.venv" || goto :failure
)
pushd backend
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2] == (3,12)" || (popd & goto :failure)
".venv\Scripts\python.exe" -m pip install -e ".[test]" || (popd & goto :failure)
".venv\Scripts\python.exe" -m pip check || (popd & goto :failure)
popd
pushd frontend
call npm.cmd ci || (popd & goto :failure)
call npm.cmd run build || (popd & goto :failure)
popd
echo Setup complete. Run start.cmd.
exit /b 0
:failure
echo Setup failed. Check Python 3.12, Node.js, npm and network.
exit /b 1
