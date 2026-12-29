@echo off
setlocal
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
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0validate_ai_coverage.ps1"
if errorlevel 1 exit /b 3
pushd "%~dp0..\native"
if not exist "..\bin" mkdir "..\bin"
cl /bigobj /nologo /std:c++20 /utf-8 /EHsc /O2 /MT /LD /Ivendor extension.cpp /Fo:extension.obj /link /MACHINE:X64 /OUT:..\bin\world_conquest.dll /IMPLIB:world_conquest.lib
set "WC_BUILD_CODE=%errorlevel%"
popd
exit /b %WC_BUILD_CODE%

:missing
echo Microsoft Visual Studio C++ build tools were not found.
exit /b 2
