@echo off
setlocal
set "RENDERER_PYTHON=%~dp0..\.venv-renderer\Scripts\python.exe"
if not exist "%RENDERER_PYTHON%" (
  echo Run Setup_New_Renderer.bat first.
  exit /b 1
)
set "WORLD_CONQUEST_RENDERER=gl"
pushd "%~dp0"
"%RENDERER_PYTHON%" world_conquest_v065_game.py
set "RENDERER_RESULT=%errorlevel%"
popd
if not "%RENDERER_RESULT%"=="0" pause
exit /b %RENDERER_RESULT%
