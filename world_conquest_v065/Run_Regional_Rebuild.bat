@echo off
setlocal
cd /d "%~dp0"
"%~dp0..\.venv-renderer\Scripts\python.exe" tools\regional_pipeline.py %*
exit /b %errorlevel%
