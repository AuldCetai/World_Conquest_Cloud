@echo off
setlocal
call "%~dp0Run_Map_Editor.bat" "%~dp0configurations\southern_organic_experiment\world_configuration.json"
exit /b %errorlevel%
