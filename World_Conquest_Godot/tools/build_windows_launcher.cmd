@echo off
setlocal
if "%~1"=="" goto usage
if not "%~2"=="" goto usage
set "WC_LAUNCHER_OUTPUT=%~f1"
set "WC_LAUNCHER_SOURCE=%~dp0windows_launcher.cpp"
if /I "%VSCMD_ARG_TGT_ARCH%"=="x64" (
  where cl.exe >nul 2>nul
  if not errorlevel 1 goto build
)
set "WC_VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%WC_VSWHERE%" goto missing
for /f "usebackq delims=" %%P in (`"%WC_VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "WC_VS=%%P"
if not defined WC_VS goto missing
call "%WC_VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 2
:build
for %%P in ("%WC_LAUNCHER_OUTPUT%") do if not exist "%%~dpP" mkdir "%%~dpP"
set "WC_LAUNCHER_TEMP=%TEMP%\WorldConquestLauncher-%RANDOM%-%RANDOM%"
mkdir "%WC_LAUNCHER_TEMP%"
if errorlevel 1 exit /b 2
pushd "%WC_LAUNCHER_TEMP%"
if errorlevel 1 exit /b 2
cl /nologo /std:c++17 /utf-8 /EHsc /O2 /MT /DUNICODE /D_UNICODE "%WC_LAUNCHER_SOURCE%" /Fo:windows_launcher.obj /Fe:"%WC_LAUNCHER_OUTPUT%" /link /SUBSYSTEM:WINDOWS /MACHINE:X64 /INCREMENTAL:NO user32.lib
set "WC_BUILD_CODE=%errorlevel%"
popd
del /q "%WC_LAUNCHER_TEMP%\windows_launcher.obj" >nul 2>nul
rd "%WC_LAUNCHER_TEMP%" >nul 2>nul
exit /b %WC_BUILD_CODE%

:usage
echo Usage: %~nx0 "output\World Conquest.exe"
exit /b 2

:missing
echo Microsoft Visual Studio x64 C++ build tools were not found.
exit /b 2
