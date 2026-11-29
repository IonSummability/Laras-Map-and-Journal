@echo off
title Lara's Map and Journal v1.0 - Windows Build
setlocal
cd /d "%~dp0"
py -3.14 -c "import struct, tkinter; assert struct.calcsize('P') == 8" || goto fail
py -3.14 -m venv .build-venv314 || goto fail
set "PY=.build-venv314\Scripts\python.exe"
"%PY%" -m pip install -r requirements-build.txt || goto fail
"%PY%" -m unittest discover -v || goto fail
"%PY%" -m PyInstaller --noconfirm --clean --windowed --onedir --name Laras_Map_and_Journal --icon journal.ico --add-data "journal.ico;." minimap.py || goto fail
"%PY%" package_release.py || goto fail
echo Build complete. See release folder. Test before upload.
pause
exit /b 0
:fail
echo Build failed. Review output above.
pause
exit /b 1
