@echo off
setlocal
set "WC_WORLD_CONFIGURATION=%~dp0configurations\southern_organic_experiment\world_configuration.json"
call "%~dp0Run_World_Conquest_GL.bat"
exit /b %errorlevel%
