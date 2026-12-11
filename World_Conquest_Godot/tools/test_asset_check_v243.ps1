param([string]$FixtureRoot = 'C:\Riski\.tools\asset-check-v243')
$ErrorActionPreference = 'Stop'
$script:checks = 0
if (Test-Path -LiteralPath $FixtureRoot) { throw 'Use an empty fixture directory.' }
$game = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$fixture = [IO.Path]::GetFullPath($FixtureRoot)
if (!$fixture.StartsWith('C:\Riski\.tools\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Fixture must stay in the workspace tools directory.' }
New-Item -ItemType Directory -Path (Join-Path $fixture 'assets\ui\terrain') -Force | Out-Null
'config_version=5' | Set-Content -LiteralPath (Join-Path $fixture 'project.godot') -Encoding ASCII
Add-Type -AssemblyName System.Drawing
function Add-Image([string]$Name) {
    $image = New-Object Drawing.Bitmap 4,4
    try { $image.SetPixel(0,0,[Drawing.Color]::Green); $image.Save((Join-Path $fixture ('assets\ui\terrain\'+$Name)),[Drawing.Imaging.ImageFormat]::Png) }
    finally { $image.Dispose() }
}
function Check-Needed([bool]$Expected) {
    $script:checks += 1
    $json = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $game 'tools\prepare_assets.ps1') -ProductRoot $fixture -CheckOnly
    if ($LASTEXITCODE -ne 0 -or ($json | ConvertFrom-Json).needs_import -ne $Expected) { throw "Unexpected import-needed state: $json" }
}
function Import-Assets {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $game 'tools\prepare_assets.ps1') -ProductRoot $fixture -Engine (Join-Path $game 'engine\Godot.exe')
    if ($LASTEXITCODE -ne 0) { throw 'Fixture import failed.' }
    $script:checks += 1
}
Add-Image 'hills-forest.png'; Check-Needed $true
Import-Assets; Check-Needed $false
Add-Image 'mountains-tundra.png'; Check-Needed $true
Import-Assets; Check-Needed $false
$metadata = Get-Content -LiteralPath (Join-Path $fixture 'assets\ui\terrain\mountains-tundra.png.import') -Raw
$match = [regex]::Match($metadata, '(?m)^path="res://([^"]+)"')
$artifact = [IO.Path]::GetFullPath((Join-Path $fixture $match.Groups[1].Value))
if (!$artifact.StartsWith($fixture+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid fixture artifact path.' }
Remove-Item -LiteralPath $artifact
Check-Needed $true
Import-Assets; Check-Needed $false
# Keep this tiny generated fixture as explicit evidence. No live assets copied.
Write-Output "PASS $script:checks startup asset-invalidation checks (first launch, unchanged, new PNG, missing artifact)."
