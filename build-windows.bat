@echo off
rem Makes "dist\Blox Fruits Overlay": a folder that runs on a PC without Python. Share the whole folder.
setlocal
cd /d "%~dp0"
call "%~dp0run-windows.bat" setup || exit /b 1
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --disable-pip-version-check "pyinstaller>=6" || goto failed
"%PY%" -m PyInstaller --noconfirm --clean --onedir --windowed --name "Blox Fruits Overlay" --add-data "gamedata.toml;." --add-data "templates.json;." --add-data "art;art" overlay.py || goto failed
echo.
echo Done. Start "dist\Blox Fruits Overlay\Blox Fruits Overlay.exe"
pause
exit /b 0

:failed
echo.
echo The build did not work. The reason is in the lines above.
echo If the overlay is running from the dist folder, close it first.
pause
exit /b 1
