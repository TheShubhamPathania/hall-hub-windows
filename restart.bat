@echo off
rem Restarts Hall Hub, for example after changing config.py
cd /d "%~dp0"
python\python.exe -X utf8 -c "import config" || (echo. & echo config.py has a mistake in it, see above. & pause & exit /b 1)
start "" python\pythonw.exe "%~dp0run.py" --restart
