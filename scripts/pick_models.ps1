<#
.SYNOPSIS
    PowerShell port of pick_models.py (same algorithm, same output for the same seed).
    Works on Windows PowerShell 5.1 and PowerShell 7 (Windows/Linux/macOS).

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File pick_models.ps1 -Tool copilot `
        -Roles researcher,devils-advocate,architect,judge -MainFamily anthropic
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('copilot', 'claude')][string]$Tool,
    [Parameter(Mandatory)][string[]]$Roles,
    [string]$Seed,
    [string[]]$Available,
    [string[]]$Exclude,
    [string]$MainFamily,
    [string]$Config
)
$ErrorActionPreference = 'Stop'
# Windows PowerShell 5.1 leaves $PSScriptRoot empty inside param() defaults
if (-not $Config) { $Config = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '..\models.json' }
$tiers = @('light', 'standard', 'heavy')

function Split-Csv([string[]]$values) { @($values | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }

function Get-Tie([string]$s, [string]$role, [string]$id) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $bytes = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes("$s|$role|$id"))
        -join ($bytes | ForEach-Object { $_.ToString('x2') })
    } finally { $sha.Dispose() }
}

function Get-TierFallbacks([string]$tier) {
    $i = [array]::IndexOf($tiers, $tier)
    $list = @($tier)
    if ($i -lt $tiers.Count - 1) { $list += $tiers[($i + 1)..($tiers.Count - 1)] }
    for ($j = $i - 1; $j -ge 0; $j--) { $list += $tiers[$j] }
    $list
}

# Lexicographic tuple comparison (ints, then ordinal strings), mirroring Python's min() on tuples
function Compare-Key($a, $b) {
    for ($k = 0; $k -lt $a.Count; $k++) {
        if ($a[$k] -is [string]) { $c = [string]::CompareOrdinal($a[$k], $b[$k]) } else { $c = $a[$k].CompareTo($b[$k]) }
        if ($c -ne 0) { return $c }
    }
    0
}

$cfg = Get-Content -Raw -Encoding UTF8 $Config | ConvertFrom-Json
if (-not $Seed) { $Seed = -join ((1..4) | ForEach-Object { '{0:x2}' -f (Get-Random -Maximum 256) }) }
$Roles = Split-Csv $Roles
$avail = Split-Csv $Available
$excl = Split-Csv $Exclude

$models = @($cfg.tools.$Tool.models)
if ($avail.Count) { $models = @($models | Where-Object { $avail -contains $_.id }) }
if ($excl.Count) { $models = @($models | Where-Object { $excl -notcontains $_.id }) }

$unknown = @($Roles | Where-Object { -not $cfg.roles.PSObject.Properties[$_] })
if ($unknown.Count) { throw "unknown roles: $($unknown -join ', ')" }

$familyCount = @{}; $modelCount = @{}
if ($MainFamily) { $familyCount[$MainFamily] = 1 }
$panel = @($Roles | Where-Object { $cfg.roles.$_.panel })
$others = @($Roles | Where-Object { -not $cfg.roles.$_.panel })
$assignments = [ordered]@{}; $warnings = @()

foreach ($role in $panel + $others) {
    $spec = $cfg.roles.$role
    $chosenTier = $null; $candidates = @()
    foreach ($t in Get-TierFallbacks $spec.tier) {
        $candidates = @($models | Where-Object { $_.tier -eq $t })
        if ($candidates.Count) { $chosenTier = $t; break }
    }
    if (-not $candidates.Count) { throw "no model available for role '$role'" }
    if ($chosenTier -ne $spec.tier) { $warnings += "${role}: no '$($spec.tier)' model available, using '$chosenTier'" }

    $best = $null; $bestKey = $null
    foreach ($m in $candidates) {
        $mc = if ($modelCount.ContainsKey($m.id)) { $modelCount[$m.id] } else { 0 }
        $tieValue = Get-Tie $Seed $role $m.id
        $fc = if ($familyCount.ContainsKey($m.family)) { $familyCount[$m.family] } else { 0 }
        if ($role -eq 'summarizer') {
            $key = @([int]$mc, $tieValue)
        } elseif ($role -eq 'judge') {
            # Never let a model grade its own output if any alternative exists; then prefer an unseen family.
            $key = @([int]$mc, [int]$fc, $tieValue)
        } else {
            $key = @([int]$fc, [int]$mc, $tieValue)
        }
        if ($null -eq $best -or (Compare-Key $key $bestKey) -lt 0) { $best = $m; $bestKey = $key }
    }
    if ($spec.panel -or $role -eq 'judge') {
        $familyCount[$best.family] = 1 + $(if ($familyCount.ContainsKey($best.family)) { $familyCount[$best.family] } else { 0 })
    }
    $modelCount[$best.id] = 1 + $(if ($modelCount.ContainsKey($best.id)) { $modelCount[$best.id] } else { 0 })
    $assignments[$role] = [ordered]@{
        model = $best.id; family = $best.family; tier = $chosenTier
        required_tier = $spec.tier; effort = $spec.effort
    }
}

if ($assignments.Contains('judge')) {
    $jf = $assignments['judge'].family
    $shared = @($panel | Where-Object { $assignments[$_].family -eq $jf })
    if ($shared.Count) { $warnings += "judge shares family '$jf' with: $($shared -join ', ')" }
}

[ordered]@{
    tool              = $Tool
    seed              = $Seed
    generated_at      = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz')
    assignments       = $assignments
    families_in_panel = @($panel | ForEach-Object { $assignments[$_].family } | Sort-Object -Unique)
    warnings          = @($warnings)
} | ConvertTo-Json -Depth 5
