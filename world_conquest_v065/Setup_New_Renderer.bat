@echo off
setlocal
set "RENDERER_ENV=%~dp0..\.venv-renderer"
if not exist "%RENDERER_ENV%\Scripts\python.exe" python -m venv "%RENDERER_ENV%"
if errorlevel 1 exit /b 1
"%RENDERER_ENV%\Scripts\python.exe" -m pip --isolated install --index-url https://pypi.org/simple -r "%~dp0renderer_next\requirements.txt"
exit /b %errorlevel%
