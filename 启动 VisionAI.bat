@echo off
cd /d "%~dp0"

if exist "%~dp0python\python.exe" (
  set "LOCAL_PYTHON=%~dp0python\python.exe"
  goto run_local
)

where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m pip install --user -r requirements.txt
  if errorlevel 1 goto install_failed
  py -3 main.py
  if errorlevel 1 pause
  exit /b
)

where python >nul 2>nul
if not errorlevel 1 (
  python -m pip install --user -r requirements.txt
  if errorlevel 1 goto install_failed
  python main.py
  if errorlevel 1 pause
  exit /b
)

echo Python was not found. Install Python 3.10 or newer, then try again.
pause
exit /b 1

:run_local
"%LOCAL_PYTHON%" -m pip install --user -r requirements.txt
if errorlevel 1 (
  goto install_failed
)
"%LOCAL_PYTHON%" main.py
if errorlevel 1 pause
exit /b

:install_failed
echo Dependency installation failed. Check your internet connection.
pause
exit /b 1
