@echo off
cd /d "%~dp0"
"%~dp0python\python.exe" "%~dp0main.py"
if errorlevel 1 pause
