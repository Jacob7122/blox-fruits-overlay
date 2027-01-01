@echo off
rem Double-click to start the overlay. The first start downloads what it needs into .venv.
rem "run-windows.bat setup" only prepares .venv (build-windows.bat uses that).
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
set "CHECK=import sys; sys.exit(sys.version_info < (3, 11) or sys.maxsize < 2**32)"

if exist "%PY%" "%PY%" -c "%CHECK%" >nul 2>nul && goto packages
set "FOUND="
py -3 -c "%CHECK%" >nul 2>nul && set "FOUND=py -3"
if not defined FOUND python -c "%CHECK%" >nul 2>nul && set "FOUND=python"
if not defined FOUND goto nopython
echo Preparing the overlay. This happens once and can take a few minutes.
%FOUND% -m venv --clear .venv || goto failed

:packages
fc /b requirements.txt .venv\installed.txt >nul 2>nul && goto start
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
copy /y requirements.txt .venv\installed.txt >nul

:start
if "%~1"=="setup" exit /b 0
start "" ".venv\Scripts\pythonw.exe" overlay.py
exit /b 0

:nopython
echo.
echo Python 3.11 or newer (64-bit) was not found.
echo Get it from https://www.python.org/downloads/windows/
echo Then start this file again.
pause
exit /b 1

:failed
echo.
echo Setting up did not work. The reason is in the lines above.
echo Check the internet connection, then start this file again.
pause
exit /b 1
