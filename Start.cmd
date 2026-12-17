@echo off
setlocal
cd /d "%~dp0"
set "PYTHONHOME="
set "PYTHONPATH="
set "CHECK=import sys,sysconfig;sys.exit(0 if sys.version_info[:2]==(3,12) and sysconfig.get_platform()=='win-amd64' else 1)"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -I -c "%CHECK%" >nul 2>&1
    if not errorlevel 1 goto ready
)
echo Creating the JobPack Python environment...
py -3.12 -I -c "%CHECK%" >nul 2>&1
if not errorlevel 1 (
    py -3.12 -I -m venv .venv
    if errorlevel 1 goto failed
    goto ready
)
python -I -c "%CHECK%" >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.12 x64 for Windows and try again. See README.md.
    goto failed
)
python -I -m venv .venv
if errorlevel 1 goto failed
:ready
".venv\Scripts\python.exe" -I prepare.py
if errorlevel 1 goto failed
where pdflatex >nul 2>&1
if errorlevel 1 (
    echo Install TeX Live and restart JobPack to enable PDF previews and downloads.
    goto launch
)
if /i "%~1"=="--test" (
    ".venv\Scripts\python.exe" -m unittest discover -s tests
    if errorlevel 1 goto failed
)
:launch
".venv\Scripts\python.exe" app.py --open
if errorlevel 1 goto failed
exit /b 0
:failed
echo JobPack could not start. Check the message above and README.md.
pause
exit /b 1
