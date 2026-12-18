@echo off
setlocal
title Project Sengoku
call "%~dp0World_Conquest_Godot\Play_World_Conquest.cmd" %*
exit /b %errorlevel%
