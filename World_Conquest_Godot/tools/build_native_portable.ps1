param(
    [Parameter(Mandatory = $true)][string]$Compiler,
    [switch]$RunRegression
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
& (Join-Path $PSScriptRoot 'validate_ai_coverage.ps1')
$compilerPath = (Resolve-Path -LiteralPath $Compiler).Path
# The GDExtension boundary is C ABI. Static runtimes keep the packaged DLL
# independent of the development toolchain. This is a build option, not a
# simulation or rendering fallback; build_native.cmd remains the MSVC option.
& $compilerPath -std=c++20 -O2 -DNDEBUG -static -shared -I native/vendor native/extension.cpp -o bin/world_conquest.dll
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$license = Join-Path (Split-Path (Split-Path $compilerPath -Parent) -Parent) 'LICENSE.TXT'
if (Test-Path -LiteralPath $license) { Copy-Item -LiteralPath $license -Destination 'bin\llvm-mingw-LICENSE.TXT' }
$runtimeLicense = Join-Path (Split-Path (Split-Path $compilerPath -Parent) -Parent) 'COPYING.MinGW-w64-runtime.txt'
if (Test-Path -LiteralPath $runtimeLicense) { Copy-Item -LiteralPath $runtimeLicense -Destination 'bin\mingw-w64-runtime-LICENSE.txt' }
if ($RunRegression) {
    foreach ($test in @('regression_v236', 'regression_v237', 'regression_v239', 'regression_v241', 'regression_v243', 'regression_v244', 'regression_v246', 'regression_v247', 'regression_v248')) {
        & $compilerPath -std=c++20 -O2 -static -I native/vendor ("tools/" + $test + ".cpp") -o ("reports/" + $test + ".exe")
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & ("./reports/" + $test + ".exe")
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
}
exit 0
