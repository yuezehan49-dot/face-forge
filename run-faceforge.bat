@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=python"
if not defined VIRTUAL_ENV if exist "venv\Scripts\python.exe" set "PYTHON_EXE=venv\Scripts\python.exe"
if not defined VIRTUAL_ENV if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"
"%PYTHON_EXE%" run.py %*
if errorlevel 1 (
    echo FaceForge could not start or finish. Check README.md and the messages above.
    pause
    exit /b 1
)
