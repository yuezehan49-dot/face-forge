@echo off
call "%~dp0run-faceforge.bat" --check %*
if not "%errorlevel%"=="0" exit /b %errorlevel%
pause
exit /b 0
