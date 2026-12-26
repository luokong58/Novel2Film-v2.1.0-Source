@echo off
setlocal
pushd "%~dp0backend" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Missing backend virtual environment. Follow README.md first.
    goto :failed
)
".venv\Scripts\python.exe" -m pip check || goto :failed
".venv\Scripts\python.exe" -m pytest -q || goto :failed
popd
pushd "%~dp0frontend" || exit /b 1
call npm.cmd run build || goto :failed
popd
git -C "%~dp0." status --short --branch || exit /b 1
echo Checks passed.
exit /b 0

:failed
popd
exit /b 1
