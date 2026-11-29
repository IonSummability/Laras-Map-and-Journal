@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -c "import struct, tkinter; assert struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 goto python
py -3 "%~dp0minimap.py"
if errorlevel 1 pause
exit /b
:python
where python >nul 2>nul
if errorlevel 1 goto missing
python -c "import struct, tkinter; assert struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 goto missing
python "%~dp0minimap.py"
if errorlevel 1 pause
exit /b
:missing
echo 64-bit Python 3 with tkinter is required. Install standard Windows Python 3.9 or newer from python.org, with Tcl/Tk enabled and Python Launcher or PATH.
pause
exit /b 1
