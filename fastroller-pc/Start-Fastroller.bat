@echo off
cd /d "%~dp0"
set "PYW=%LOCALAPPDATA%\Python\pythoncore-3.15-64\pythonw.exe"
if exist "%PYW%" (
    start "" "%PYW%" fastroller_gui.py
    exit /b 0
)
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw fastroller_gui.py
    exit /b 0
)
python fastroller_gui.py
if errorlevel 1 pause
