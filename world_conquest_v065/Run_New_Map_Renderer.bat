@echo off
setlocal
set "RENDERER_PYTHON=%~dp0..\.venv-renderer\Scripts\python.exe"
if not exist "%RENDERER_PYTHON%" (
  echo Run Setup_New_Renderer.bat first. The existing game environment is unchanged.
  exit /b 1
)
pushd "%~dp0"
"%RENDERER_PYTHON%" -m renderer_next %*
set "RENDERER_RESULT=%errorlevel%"
popd
exit /b %RENDERER_RESULT%
