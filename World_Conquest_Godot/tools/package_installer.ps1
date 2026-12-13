<#
  Build the per-user Windows setup from an already prepared launcher ZIP.
  Keep the original ZIP unchanged. No installer SDK or network is required.
  Verify with Start-Process -FilePath $setup -ArgumentList '--verify' -WindowStyle Hidden -Wait -PassThru
  For a smoke test pass --test-extract "C:\path to a fresh folder" instead.
  Both test modes are noninteractive and skip shortcuts, registration and game launch.
#>
param(
    [Parameter(Mandatory = $true)][string]$ZipPath,
    [Parameter(Mandatory = $true)][string]$OutputPath
)
$ErrorActionPreference = 'Stop'
$inputZip = (Get-Item -LiteralPath $ZipPath -ErrorAction Stop).FullName
$destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
$folder = Split-Path -Parent $destination
if ([IO.Path]::GetExtension($destination) -ine '.exe' -or (Test-Path -LiteralPath $destination) -or !(Test-Path -LiteralPath $folder -PathType Container)) {
    throw 'Choose an unused .exe name in an existing output folder.'
}
$compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$painting = Join-Path (Split-Path -Parent $PSScriptRoot) 'assets/backgrounds/japan_menu_dawn.png'
$scratch = Join-Path $folder ('.wc-setup-' + [guid]::NewGuid().ToString('N') + '.exe')
$icon = $scratch + '.ico'
Add-Type -AssemblyName System.Drawing
# A small gold torii crest for Setup, shortcuts, Settings and Uninstall.
function Write-WorldConquestIcon([string]$Path) {
    $tile = [Drawing.Bitmap]::new(128, 128)
    $graphics = [Drawing.Graphics]::FromImage($tile)
    $gold = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(249,202,115))
    $ink = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(15,32,34))
    $stream = [IO.MemoryStream]::new()
    try {
        $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $graphics.FillEllipse($ink, 0, 0, 127, 127)
        $graphics.FillEllipse($gold, 4, 4, 119, 119)
        $graphics.FillEllipse($ink, 9, 9, 109, 109)
        $graphics.FillRectangle($gold, 40, 43, 10, 54)
        $graphics.FillRectangle($gold, 78, 43, 10, 54)
        $graphics.FillRectangle($gold, 27, 58, 74, 8)
        $graphics.FillRectangle($gold, 60, 44, 8, 15)
        $graphics.FillRectangle($gold, 36, 92, 18, 8)
        $graphics.FillRectangle($gold, 74, 92, 18, 8)
        $graphics.FillPolygon($gold, [Drawing.Point[]]@([Drawing.Point]::new(19,31),[Drawing.Point]::new(64,36),[Drawing.Point]::new(109,31),[Drawing.Point]::new(102,44),[Drawing.Point]::new(64,47),[Drawing.Point]::new(26,44)))
        $tile.Save($stream, [Drawing.Imaging.ImageFormat]::Png)
        $writer = [IO.BinaryWriter]::new([IO.File]::Open($Path, [IO.FileMode]::CreateNew))
        try {
            $writer.Write([byte[]]@(0,0,1,0,1,0,128,128,0,0,1,0,32,0))
            $writer.Write([int]$stream.Length)
            $writer.Write([int]22)
            $writer.Write($stream.ToArray())
        } finally { $writer.Dispose() }
    } finally { $stream.Dispose(); $gold.Dispose(); $ink.Dispose(); $graphics.Dispose(); $tile.Dispose() }
}
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$source = [IO.File]::OpenRead($inputZip)
try {
    $zip = [IO.Compression.ZipArchive]::new($source, [IO.Compression.ZipArchiveMode]::Read, $true)
    try {
        [long]$bytes = 0
        foreach ($file in $zip.Entries) {
            if (!$file.FullName.StartsWith('World Conquest/', [StringComparison]::Ordinal)) {
                throw 'Expected a single World Conquest/ folder inside the launcher ZIP.'
            }
            $bytes += $file.Length
        }
        foreach ($required in 'World Conquest.exe','game/project.godot','game/engine/Godot.exe','game/bin/world_conquest.dll','game/.godot/extension_list.cfg','game/.godot/wc_packaged_assets') {
            if (!$zip.GetEntry("World Conquest/$required")) { throw "Required launcher file missing: $required" }
        }
    } finally { $zip.Dispose() }
    Write-WorldConquestIcon $icon
    & $compiler /nologo /target:winexe /platform:x64 /optimize+ /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.IO.Compression.dll /r:Microsoft.CSharp.dll "/resource:$painting,Dawn.png" "/win32icon:$icon" "/out:$scratch" (Join-Path $PSScriptRoot 'windows_installer.cs')
    if ($LASTEXITCODE -ne 0) { throw 'Windows setup compilation failed.' }
    $source.Position = 0
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $hash = $sha.ComputeHash($source) } finally { $sha.Dispose() }
    $source.Position = 0
    $outStream = [IO.File]::Open($scratch, [IO.FileMode]::Append)
    try {
        $source.CopyTo($outStream)
        $footer = [IO.BinaryWriter]::new($outStream)
        $footer.Write([Text.Encoding]::ASCII.GetBytes('WCSET001'))
        $footer.Write([long]$source.Length)
        $footer.Write($bytes)
        $footer.Write($hash)
        $footer.Flush()
    } finally { $outStream.Dispose() }
    [IO.File]::Move($scratch, $destination)
    Write-Output "Windows setup ready: $destination"
} finally {
    $source.Dispose()
    if (Test-Path -LiteralPath $icon -PathType Leaf) { Remove-Item -LiteralPath $icon -Force }
    if (Test-Path -LiteralPath $scratch -PathType Leaf) { Remove-Item -LiteralPath $scratch -Force }
}
