@echo off
setlocal
set "APPDATA=%TEMP%\WorldConquest-Japan-Atlas-v253"
set "LOCALAPPDATA=%APPDATA%"
if not exist "%APPDATA%" mkdir "%APPDATA%"
call "%~dp0Play_World_Conquest.cmd" --script res://tools/japan_atlas_view.gd %*
exit /b %errorlevel%
