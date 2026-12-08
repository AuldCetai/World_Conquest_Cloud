@echo off
setlocal
cd /d "%~dp0"
"%~dp0..\.venv-renderer\Scripts\python.exe" prototypes\religious_warfare\app.py %*
