param(
    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
if ([IO.Path]::GetExtension($output) -ine '.zip' -or (Test-Path -LiteralPath $output)) {
    throw 'Choose a new .zip file for the output.'
}
if (-not (Test-Path -LiteralPath (Split-Path -Parent $output) -PathType Container)) {
    throw 'The output directory must exist.'
}

$required = @(
    'engine/Godot.exe', 'bin/world_conquest.dll',
    'data/scenarios/japan_1400/atlas_roads.bin', 'data/scenarios/japan_1400/fishing_routes.bin',
    'data/scenarios/japan_1400/meadow_relief.bin',
    'data/scenarios/japan_1400/polygons.json', 'data/scenarios/japan_1400/render_triangles.json',
    'data/scenarios/north_america/polygons.json', 'data/scenarios/north_america/geometry.bin',
    'data/scenarios/north_america/borders.bin', 'data/scenarios/world_1400/polygons.json',
    'data/scenarios/world_1400/geometry.bin', 'data/scenarios/world_1400/borders.bin'
)
foreach ($file in $required) {
    $item = Get-Item -LiteralPath (Join-Path $project $file) -ErrorAction SilentlyContinue
    if (-not $item -or $item.Length -lt 1024) {
        throw "Missing release data: $file. Fetch Git LFS files and build the native DLL first."
    }
}

$tempRoot = (Resolve-Path -LiteralPath (Split-Path -Parent $output)).Path
$stage = Join-Path $tempRoot ('WorldConquest-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    $distribution = Join-Path $stage 'World Conquest'
    $game = Join-Path $distribution 'game'
    New-Item -ItemType Directory -Path $game | Out-Null
    foreach ($directory in 'assets', 'data', 'editor', 'map', 'ui') {
        robocopy (Join-Path $project $directory) (Join-Path $game $directory) /E /XD configurations __pycache__ /XF *.wcport *.log *.tmp /R:2 /W:1 /NFL /NDL /NJH /NJS /NP
        if ($LASTEXITCODE -ge 8) { throw "Could not copy $directory." }
    }
    New-Item -ItemType Directory -Path (Join-Path $game 'engine'), (Join-Path $game 'bin') | Out-Null
    foreach ($file in 'engine/Godot.exe', 'engine/LICENSE.txt', 'engine/COPYRIGHT.txt', 'engine/.gdignore', 'bin/world_conquest.dll', 'project.godot', 'world_conquest.gdextension', 'world_conquest.gdextension.uid') {
        Copy-Item -LiteralPath (Join-Path $project $file) -Destination (Join-Path $game $file)
    }
    Copy-Item -LiteralPath (Join-Path $project 'native/vendor/nlohmann/LICENSE.MIT') -Destination (Join-Path $game 'bin/nlohmann-LICENSE.MIT')
    foreach ($notice in 'llvm-mingw-LICENSE.TXT', 'mingw-w64-runtime-LICENSE.txt') {
        $runtimeLicense = Join-Path $project "bin/$notice"
        if (Test-Path -LiteralPath $runtimeLicense) {
            Copy-Item -LiteralPath $runtimeLicense -Destination (Join-Path $game "bin/$notice")
        }
    }

    $launcher = Join-Path $distribution 'World Conquest.exe'
    & (Join-Path $PSScriptRoot 'build_windows_launcher.cmd') $launcher
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
        throw 'Could not build the Windows launcher.'
    }
    @'
World Conquest v253 - Japan | Windows x64

Extract the entire ZIP first, then open World Conquest.exe.
Keep the game folder next to the launcher. No separate installation is required.
Choose New Campaign to see the starting harbors. Toggle fog with the Fog button
beside Borders only. The music controls work on the title screen and in game.
'@ | Set-Content -LiteralPath (Join-Path $distribution 'OLVASS_EL.txt') -Encoding UTF8

    # Keep the import editor's profile inside the staging directory.
    New-Item -ItemType File -Path (Join-Path $game 'engine/_sc_') | Out-Null
    $importLog = Join-Path $stage 'godot-import.log'
    Write-Host 'Preparing Godot assets for first launch...'
    $engine = Start-Process -FilePath (Join-Path $game 'engine/Godot.exe') -ArgumentList @('--headless', '--path', "`"$game`"", '--import', '--log-file', "`"$importLog`"") -PassThru -Wait -WindowStyle Hidden
    $imported = Join-Path $game '.godot/imported'
    if ($engine.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $imported -PathType Container) -or -not (Get-ChildItem -LiteralPath $imported -Filter '*.ctex' | Select-Object -First 1)) {
        if (Test-Path -LiteralPath $importLog) { Get-Content -LiteralPath $importLog -Tail 18 }
        throw 'Godot asset import failed.'
    }

    if ((Select-String -LiteralPath $importLog -Pattern '^\s*(SCRIPT ERROR|SHADER ERROR|ERROR):' -Quiet) -or
        !(Test-Path -LiteralPath (Join-Path $game '.godot/extension_list.cfg'))) {
        throw 'Godot reported import errors or the native extension list is missing.'
    }
    # The portable launcher starts without the editor or PowerShell. All
    # soundtrack streams must therefore be available in the packaged cache.
    foreach ($source in Get-ChildItem -LiteralPath (Join-Path $game 'assets/audio') -File) {
        if ($source.Extension -notin '.ogg','.wav') { continue }
        $info = Get-Content -LiteralPath ($source.FullName + '.import') -Raw
        $path = [regex]::Match($info, '(?m)^path="res://(\.godot/imported/[^"]+)"')
        if (!$path.Success -or !(Test-Path -LiteralPath (Join-Path $game $path.Groups[1].Value) -PathType Leaf)) {
            throw "Missing imported sound: $($source.Name)"
        }
    }

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archivePath = Join-Path $stage 'release.zip'
    $zip = [IO.Compression.ZipFile]::Open($archivePath, [IO.Compression.ZipArchiveMode]::Create)
    try {
        $zip.CreateEntry('World Conquest/game/.godot/wc_packaged_assets') | Out-Null
        foreach ($file in Get-ChildItem -LiteralPath $distribution -Recurse -File -Force) {
            $relative = $file.FullName.Substring($distribution.Length + 1).Replace('\', '/')
            if ($relative -match '^game/engine/(?:_sc_|editor_data/|userdata/)' -or
                ($relative.StartsWith('game/.godot/') -and $relative -notmatch '^game/\.godot/(?:imported/|\.gdignore$|extension_list\.cfg$|global_script_class_cache\.cfg$|uid_cache\.bin$)')) {
                continue
            }
            [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $file.FullName, "World Conquest/$relative", [IO.Compression.CompressionLevel]::Optimal) | Out-Null
        }
    } finally {
        $zip.Dispose()
    }
    Move-Item -LiteralPath $archivePath -Destination $output
    Write-Host "Ready: $output"
} finally {
    $resolved = (Resolve-Path -LiteralPath $stage).Path
    if ($resolved -ieq $stage -and (Split-Path -Parent $resolved) -ieq $tempRoot) {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
