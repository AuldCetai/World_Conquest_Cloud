param([string]$ProductRoot = (Join-Path $PSScriptRoot '..'), [string]$Engine = '', [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$product = (Resolve-Path -LiteralPath $ProductRoot).Path
if (!$Engine) { $Engine = Join-Path $product 'engine\Godot.exe' }
$manifest = Join-Path $product '.godot\wc_assets_manifest.json'
$watch = @('.png','.jpg','.jpeg','.webp','.svg','.ttf','.otf','.wav','.ogg','.mp3','.import')
function Get-InventoryHash([bool]$Imported) {
    $folder = if ($Imported) { Join-Path $product '.godot\imported' } else { Join-Path $product 'Assets' }
    if (!(Test-Path -LiteralPath $folder)) { return '' }
    $rows = [System.Collections.Generic.List[string]]::new()
    foreach ($path in [IO.Directory]::EnumerateFiles($folder, '*', [IO.SearchOption]::AllDirectories)) {
        $file = [IO.FileInfo]::new($path)
        if ($Imported -or $watch -contains $file.Extension.ToLowerInvariant()) {
            $rows.Add($path.Substring($product.Length) + '|' + $file.Length + '|' + $file.LastWriteTimeUtc.Ticks)
        }
    }
    $rows.Sort([StringComparer]::Ordinal)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes([string]::Join("`n", $rows)))).Replace('-','') }
    finally { $sha.Dispose() }
}
$clock = [Diagnostics.Stopwatch]::StartNew()
$sourceHash = Get-InventoryHash $false
$artifactHash = Get-InventoryHash $true
$saved = $null
if (Test-Path -LiteralPath $manifest) {
    try { $saved = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json } catch { $saved = $null }
}
$needed = !$saved -or $saved.source -ne $sourceHash -or $saved.imported -ne $artifactHash -or !$artifactHash
if ($CheckOnly) {
    Write-Output (@{needs_import=[bool]$needed;check_ms=$clock.Elapsed.TotalMilliseconds} | ConvertTo-Json -Compress)
    exit 0
}
if ($needed) {
    Write-Output 'Preparing new or changed game assets...'
    $log = Join-Path $product 'reports\godot-import.log'
    New-Item -ItemType Directory -Force -Path (Split-Path $log) | Out-Null
    $process = Start-Process -FilePath $Engine -ArgumentList @('--headless','--path',('"'+$product+'"'),'--import','--log-file',('"'+$log+'"')) -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "Godot import failed ($($process.ExitCode)); see $log" }
    if (!(Test-Path -LiteralPath (Join-Path $product '.godot\imported'))) { throw 'Godot did not create its import cache.' }
    # Validate that every terrain source has an imported resource, including assets
    # copied into a previously initialized package. Never mark failed work ready.
    foreach ($image in Get-ChildItem -LiteralPath (Join-Path $product 'assets\ui\terrain') -File -Filter '*.png') {
        $sidecar = $image.FullName + '.import'
        if (!(Test-Path -LiteralPath $sidecar)) { throw "Missing import metadata: $sidecar" }
        $metadata = Get-Content -LiteralPath $sidecar -Raw
        $match = [regex]::Match($metadata, '(?m)^path="res://([^"]+)"')
        if (!$match.Success -or !(Test-Path -LiteralPath (Join-Path $product $match.Groups[1].Value))) { throw "Missing imported texture: $($image.Name)" }
    }
    @{source=(Get-InventoryHash $false); imported=(Get-InventoryHash $true);schema=1} | ConvertTo-Json | Set-Content -LiteralPath ($manifest+'.tmp') -Encoding UTF8
    Move-Item -LiteralPath ($manifest+'.tmp') -Destination $manifest -Force
}
Write-Output ("Asset check: {0:N1} ms; imported={1}" -f $clock.Elapsed.TotalMilliseconds, [bool]$needed)
