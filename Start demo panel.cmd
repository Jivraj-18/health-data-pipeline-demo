@echo off
title Orvendale demo panel
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Setting up for the first time. This takes a minute or two.
  py -3 -m venv .venv || goto failed
)
".venv\Scripts\python.exe" -c "import mssql_python, snowflake.connector, azure.identity, dotenv, faker, requests" 2>nul
if errorlevel 1 ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r panel\requirements.txt || goto failed
".venv\Scripts\python.exe" -W ignore panel\server.py
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo The panel could not start. The message above says why.
pause
exit /b 1
