param(
    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
if ([IO.Path]::GetExtension($output) -ine '.exe' -or (Test-Path -LiteralPath $output)) {
    throw 'Choose a new .exe file for the output.'
}
$outputFolder = Split-Path -Parent $output
if (-not (Test-Path -LiteralPath $outputFolder -PathType Container)) {
    throw 'The output directory must exist.'
}
foreach ($required in 'engine/Godot.exe', 'bin/world_conquest.dll', '.godot/extension_list.cfg', '.godot/imported') {
    if (-not (Test-Path -LiteralPath (Join-Path $project $required))) {
        throw "Missing $required. Build the native library and import the project in Godot."
    }
}
foreach ($scenario in 'world_1400', 'north_america', 'japan_1400') {
    $polygons = Get-Item -LiteralPath (Join-Path $project "data/scenarios/$scenario/polygons.json")
    if ($polygons.Length -lt 1024) { throw "Git LFS map data is missing for $scenario." }
}

$csc = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
if (-not (Test-Path -LiteralPath $csc -PathType Leaf)) { throw 'The .NET Framework 4 compiler is required to build the launcher.' }

$scratch = [guid]::NewGuid().ToString('N')
$stub = Join-Path $outputFolder ('.wc-launcher-' + $scratch + '.exe')
$payload = Join-Path $outputFolder ('.wc-payload-' + $scratch + '.tmp')
try {
    & $csc /nologo /target:winexe /platform:x64 /optimize+ /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.IO.Compression.dll "/out:$stub" (Join-Path $PSScriptRoot 'standalone_launcher.cs')
    if ($LASTEXITCODE -ne 0) { throw 'Windows launcher compilation failed.' }

    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::Open($payload, [IO.Compression.ZipArchiveMode]::Create)
    try {
        $allowedRoot = @('assets', 'bin', 'data', 'editor', 'engine', 'map', 'native', 'reports', 'tools', 'ui')
        foreach ($file in Get-ChildItem -LiteralPath $project -Recurse -File -Force) {
            $relative = $file.FullName.Substring($project.Length + 1).Replace('\', '/')
            if ($relative -match '(^|/)(configurations|__pycache__)(/|$)|\.(wcport|log|tmp|err|pid|pyc)$') { continue }
            if ($relative -match '^native/(extension\.obj|world_conquest\.(lib|exp|pdb))$') { continue }
            if ($relative.StartsWith('.godot/')) {
                if ($relative -notmatch '^\.godot/(imported/|\.gdignore$|extension_list\.cfg$|global_script_class_cache\.cfg$|uid_cache\.bin$)') { continue }
            } elseif ($relative.Contains('/') -and $relative.Split('/')[0] -notin $allowedRoot) {
                continue
            }
            if ($relative -match '^engine/(_sc_|editor_data/|userdata/)|^reports/(?!PYTHON_PARITY_AUDIT\.txt$|VALIDATION_V\d+\.txt$)|^(bin|tools)/.*\.exe$') { continue }
            $compression = [IO.Compression.CompressionLevel]::Fastest
            [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $file.FullName, "game/$relative", $compression) | Out-Null
        }
        $marker = $zip.CreateEntry('game/.godot/wc_packaged_assets')
        $marker.Open().Dispose()
    } finally { $zip.Dispose() }

    $sha = [Security.Cryptography.SHA256]::Create()
    $input = [IO.File]::OpenRead($payload)
    try {
        $digest = $sha.ComputeHash($input)
        $input.Position = 0
        $package = [IO.File]::Open($stub, [IO.FileMode]::Append)
        try {
            $input.CopyTo($package)
            $footer = [IO.BinaryWriter]::new($package)
            $footer.Write([Text.Encoding]::ASCII.GetBytes('WCPKG001'))
            $footer.Write([long]$input.Length)
            $footer.Write($digest)
            $footer.Flush()
        } finally { $package.Dispose() }
    } finally {
        $input.Dispose()
        $sha.Dispose()
    }
    Move-Item -LiteralPath $stub -Destination $output
    Write-Output "Ready: $output"
} finally {
    foreach ($path in @($stub, $payload)) {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
    }
}
