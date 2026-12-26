@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=python"
if not defined VIRTUAL_ENV if exist "venv\Scripts\python.exe" set "PYTHON_EXE=venv\Scripts\python.exe"
if not defined VIRTUAL_ENV if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"
"%PYTHON_EXE%" run.py %*
set "FF_EXIT=%errorlevel%"
if "%FF_EXIT%"=="0" exit /b 0
set "FF_CODEPAGE="
for /f "tokens=2 delims=:" %%P in ('chcp') do set "FF_CODEPAGE=%%P"
chcp 65001 >nul
echo 幻颜启动或处理失败。请查看上方报错，并按 README.md 检查 Python 环境和依赖。
echo FaceForge could not start or finish. Check the error above and the setup steps in README.en.md.
if defined FF_CODEPAGE chcp %FF_CODEPAGE% >nul
pause
exit /b %FF_EXIT%
