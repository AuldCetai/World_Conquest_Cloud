@echo off
setlocal
if defined GODOT_EXE if exist "%GODOT_EXE%" goto run
set "GODOT_EXE=%~dp0engine\Godot.exe"
if exist "%GODOT_EXE%" goto run
set "GODOT_EXE=%USERPROFILE%\Desktop\EmberDepths\engine\Godot.exe"
if exist "%GODOT_EXE%" goto run
for /f "delims=" %%P in ('where godot.exe 2^>nul') do set "GODOT_EXE=%%P"
if exist "%GODOT_EXE%" goto run
echo Godot 4.7 was not found. Set GODOT_EXE to the path of Godot.exe.
pause
exit /b 1
:run
for %%F in ("%GODOT_EXE%" "%~dp0data\scenarios\world_1400\geometry.bin" "%~dp0data\scenarios\north_america\geometry.bin" "%~dp0data\scenarios\japan_1400\render_triangles.json") do (
  if not exist "%%~fF" goto need_lfs
  if %%~zF LSS 1024 goto need_lfs
)
if not exist "%~dp0bin\world_conquest.dll" (
  echo The C++ campaign library is missing. Run tools\build_native.cmd first.
  pause
  exit /b 1
)
if not exist "%~dp0.godot\wc_assets_imported" (
  echo Preparing the game assets for the first launch...
  start "World Conquest asset import" /wait "%GODOT_EXE%" --headless --path "%~dp0." --import --log-file "%~dp0reports\godot-import.log"
  if errorlevel 1 goto import_failed
  if not exist "%~dp0.godot\imported\" goto import_failed
  type nul > "%~dp0.godot\wc_assets_imported"
)
if /I "%~1"=="--test" goto test
"%GODOT_EXE%" --path "%~dp0." %*
exit /b %errorlevel%
:test
set "WC_TEST_SCENARIO=%~2"
if not defined WC_TEST_SCENARIO set "WC_TEST_SCENARIO=japan_1400"
start "World Conquest tests" /wait "%GODOT_EXE%" --headless --path "%~dp0." --log-file "%~dp0reports\godot-smoke.log" --script res://tools/smoke.gd -- --smoke "--scenario=%WC_TEST_SCENARIO%"
set "WC_TEST_CODE=%errorlevel%"
type "%~dp0reports\godot-smoke.log"
exit /b %WC_TEST_CODE%
:need_lfs
echo Required game files are missing. Run git lfs pull from the repository.
pause
exit /b 1
:import_failed
echo Godot could not prepare the assets. See reports\godot-import.log.
pause
exit /b 1
