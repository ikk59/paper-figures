#requires -Version 7.0
<#
.SYNOPSIS
  Sync (or verify) the authoritative figure-kit package into the bundled figure skills.

.DESCRIPTION
  Each skill is distributed as a whole directory, so skills/figure-redraw and
  skills/figure-compose each embed a vendored copy at scripts/figure_kit.
  Authoritative source: figure-kit/figure_kit. Never edit the vendored copies
  directly.

.EXAMPLE
  pwsh scripts/sync-figure-kit.ps1
  pwsh scripts/sync-figure-kit.ps1 -Check
#>
[CmdletBinding()]
param(
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$Toolbox = Split-Path -Parent $PSScriptRoot
$Source = Join-Path $Toolbox 'figure-kit\figure_kit'
$Targets = @(
    (Join-Path $Toolbox 'skills\figure-redraw\scripts\figure_kit'),
    (Join-Path $Toolbox 'skills\figure-compose\scripts\figure_kit')
)

if (-not (Test-Path -LiteralPath (Join-Path $Source '__init__.py'))) {
    throw "Authoritative package not found: $Source"
}

function Get-RelativeHashes {
    param([string]$Root)
    $out = [ordered]@{}
    if (-not (Test-Path -LiteralPath $Root)) { return $out }
    Get-ChildItem -LiteralPath $Root -Recurse -File | ForEach-Object {
        $rel = [System.IO.Path]::GetRelativePath($Root, $_.FullName).Replace('\', '/')
        if ($rel -match '(^|/)__pycache__/' -or $rel.EndsWith('.pyc')) { return }
        $out[$rel] = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    return $out
}

function Compare-Tree {
    param([string]$Target)
    $a = Get-RelativeHashes $Source
    $b = Get-RelativeHashes $Target
    $diffs = @()
    foreach ($k in $a.Keys) {
        if (-not $b.Contains($k)) { $diffs += "missing: $k" }
        elseif ($a[$k] -ne $b[$k]) { $diffs += "changed: $k" }
    }
    foreach ($k in $b.Keys) {
        if (-not $a.Contains($k)) { $diffs += "extra: $k" }
    }
    return $diffs
}

if (-not $Check) {
    foreach ($t in $Targets) {
        if (Test-Path -LiteralPath $t) { Remove-Item -LiteralPath $t -Recurse -Force }
        $parent = Split-Path -Parent $t
        if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
        Copy-Item -LiteralPath $Source -Destination $t -Recurse
        Write-Host "synced: $t"
    }
}

$failed = $false
foreach ($t in $Targets) {
    $diffs = @(Compare-Tree $t)
    if ($diffs.Count -gt 0) {
        $failed = $true
        Write-Host "MISMATCH: $t"
        $diffs | ForEach-Object { Write-Host "  $_" }
    } else {
        Write-Host "hash-identical: $t"
    }
}
if ($failed) { exit 1 }
Write-Host "figure-kit vendored copies are hash-identical to authoritative source."
exit 0
