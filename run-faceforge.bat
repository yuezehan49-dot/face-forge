@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PYTHONHOME="
set "PYTHONPATH="
set "FF_CODEPAGE="
for /f "tokens=2 delims=:" %%P in ('chcp') do set "FF_CODEPAGE=%%P"
chcp 65001 >nul

set "PYTHON_EXE=python"
if exist ".faceforge-runtime\python\python.exe" set "PYTHON_EXE=.faceforge-runtime\python\python.exe"
if exist "venv\Scripts\python.exe" set "PYTHON_EXE=venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"
if /i "%~1"=="--setup" goto setup
if not "%~1"=="" goto run
if exist ".venv\Scripts\python.exe" goto setup
if exist "venv\Scripts\python.exe" goto run
echo 首次启动会按需下载 Python、依赖和视频工具到项目目录，然后启动并准备模型。
echo First run downloads missing Python, dependencies and video tools locally, then starts FaceForge and prepares models.
choice /c YN /m "继续安装 / Continue"
if errorlevel 2 goto success
if not errorlevel 1 goto success

:setup
set "MODE=--startup"
if /i "%~1"=="--setup" set "MODE="
if exist ".venv\Scripts\python.exe" goto prepare
set "PYTHON_EXE=.faceforge-runtime\python\python.exe"
if exist "%PYTHON_EXE%" goto prepare
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
    set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python312\python.exe"
    goto prepare
)
if defined pythonLocation if exist "%pythonLocation%\python.exe" (
    set "PYTHON_EXE=%pythonLocation%\python.exe"
    goto prepare
)
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
py -3.12 -c "import sys; sys.exit(sys.maxsize < 2**32)" >nul 2>&1
if not errorlevel 1 goto launcher
call :fetch_python
if errorlevel 1 goto fetch_error

:prepare
"%PYTHON_EXE%" setup_faceforge.py %MODE%
goto prepared
:launcher
py -3.12 setup_faceforge.py %MODE%
:prepared
if not "%errorlevel%"=="0" goto failure
if not defined MODE goto success
echo 正在启动幻颜… / Starting FaceForge…
set "PYTHON_EXE=.venv\Scripts\python.exe"

:run
"%PYTHON_EXE%" run.py %*
if not "%errorlevel%"=="0" goto failure
:success
if defined FF_CODEPAGE chcp %FF_CODEPAGE% >nul
exit /b 0

:fetch_python
if /i not "%PROCESSOR_ARCHITECTURE%"=="AMD64" if /i not "%PROCESSOR_ARCHITEW6432%"=="AMD64" exit /b 1
echo 正在为幻颜下载 Python 3.12… / Downloading Python 3.12 for FaceForge…
set "STAGE=.faceforge-python.%RANDOM%-%RANDOM%"
mkdir "%STAGE%" || exit /b 1
curl.exe --fail --location --proto "=https" --retry 2 --connect-timeout 20 --progress-bar "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%%2B20261215-x86_64-pc-windows-msvc-install_only.tar.gz" -o "%STAGE%\python.tar.gz" || goto interrupted
certutil.exe -hashfile "%STAGE%\python.tar.gz" SHA256 | findstr.exe /i /x "b5bd28026facbca690b9bd546d98e638a1fa9351298de0896f0d31073c4e7a81" >nul || goto interrupted
tar.exe -xzf "%STAGE%\python.tar.gz" -C "%STAGE%" || goto interrupted
del "%STAGE%\python.tar.gz" || goto interrupted
ren "%STAGE%" ".faceforge-runtime" || goto interrupted
exit /b 0
:interrupted
rmdir /s /q "%STAGE%"
exit /b 1

:fetch_error
echo 无法获取 Python，请检查网络或安装 64 位 Python 3.12。 / Check the connection or install 64-bit Python 3.12.
set "FF_EXIT=1"
goto show_error
:failure
set "FF_EXIT=%errorlevel%"
:show_error
echo 幻颜启动或处理失败。请查看上方报错，并按 README.md 检查 Python 环境和依赖。
echo FaceForge could not start or finish. Check the error above and the setup steps in README.en.md.
if defined FF_CODEPAGE chcp %FF_CODEPAGE% >nul
if not defined GITHUB_ACTIONS pause
exit /b %FF_EXIT%
