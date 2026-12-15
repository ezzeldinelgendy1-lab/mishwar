@echo off
rem Installs the packages if needed, then starts the site.
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
python run.py
pause
