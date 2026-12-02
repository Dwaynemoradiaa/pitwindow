@echo off
setlocal
cd /d "%~dp0"
set "PYEXE=.venv\Scripts\python.exe"
if exist "%PYEXE%" goto launch
where py >nul 2>nul
if errorlevel 1 goto usepython
py -3.12 -c "import sys" >nul 2>nul
if errorlevel 1 goto defaultpy
py -3.12 -m venv .venv
goto checkenv
:defaultpy
py -3 -m venv .venv
goto checkenv
:usepython
python -m venv .venv
:checkenv
if not exist "%PYEXE%" goto failed
:launch
"%PYEXE%" -c "import fastapi, uvicorn" >nul 2>nul
if not errorlevel 1 goto run
"%PYEXE%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:run
"%PYEXE%" launch_pitwindow.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo PitWindow could not start. Read the error above. Python 3.12 is recommended.
pause
exit /b 1
