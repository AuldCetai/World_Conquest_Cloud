@echo off
setlocal
cd /d "%~dp0"
"%~dp0..\.venv-renderer\Scripts\python.exe" prototypes\trade_population\app.py %*
exit /b %errorlevel%
