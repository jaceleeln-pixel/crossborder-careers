@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=python"
if exist "%USERPROFILE%\.cache\python-embed\python.exe" set "PYTHON=%USERPROFILE%\.cache\python-embed\python.exe"
if defined CBC_PYTHON set "PYTHON=%CBC_PYTHON%"

"%PYTHON%" "%~dp0harvester\scheduler.py" --once >> "%~dp0harvester\monitor.log" 2>&1
exit /b %ERRORLEVEL%
