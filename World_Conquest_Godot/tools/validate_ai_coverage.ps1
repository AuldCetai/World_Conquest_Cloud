$ErrorActionPreference = 'Stop'
$product = Split-Path $PSScriptRoot -Parent
$source = [IO.File]::ReadAllText((Join-Path $product 'native/simulation.hpp'))
$catalog = Get-Content -LiteralPath (Join-Path $product 'data/content/ai_capabilities.json') -Raw | ConvertFrom-Json
$commands = @([regex]::Matches($source, 'command\s*==\s*"([a-z_]+)"') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
foreach ($name in $commands) {
    $property = $catalog.commands.PSObject.Properties[$name]
    if (!$property -or $property.Value.kind -notin @('planner', 'interface') -or [string]::IsNullOrWhiteSpace($property.Value.implementation)) {
        throw "Missing/invalid AI integration decision for command: $name. See AI_MECHANICS_CONTRACT.txt."
    }
}
Write-Output "PASS AI integration registry: $($commands.Count) commands; behavior requires separate fixtures."
