@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import argon2,psycopg" 2>nul || "%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
start "CampusMeal Reference" "%PY%" reference.py
"%PY%" server.py
if not errorlevel 1 exit /b
:failed
pause
