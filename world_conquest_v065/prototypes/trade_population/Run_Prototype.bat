@echo off
setlocal
cd /d "%~dp0"
python app.py %*
exit /b %errorlevel%
