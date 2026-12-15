@echo off
rem Stops Hall Hub until the next sign-in, or until restart.bat
cd /d "%~dp0"
start "" /wait python\pythonw.exe "%~dp0run.py" --stop
