<#
.SYNOPSIS
    PowerShell equivalent of heap_dump_report.sh (Windows PowerShell 5.1 / PowerShell 7).

.DESCRIPTION
    heap_dump_report.ps1 <heap.hprof>                  Eclipse MAT headless (ParseHeapDump.bat): Leak Suspects,
                                                       System Overview, Top Components -> text under <heap>_mat\
    heap_dump_report.ps1 <histo1.txt> [histo2.txt ...] Class histograms (jcmd GC.class_histogram / jmap -histo):
                                                       top classes of the last one and growth first -> last.
    Env: MAT_HOME (folder with ParseHeapDump.bat), TOP (default 25).
#>
param([Parameter(Mandatory, ValueFromRemainingArguments)][string[]]$Files)
$ErrorActionPreference = 'Stop'
$top = if ($env:TOP) { [int]$env:TOP } else { 25 }

function Find-Mat {
    $candidates = @()
    if ($env:MAT_HOME) { $candidates += (Join-Path $env:MAT_HOME 'ParseHeapDump.bat') }
    $cmd = Get-Command ParseHeapDump.bat -ErrorAction SilentlyContinue
    if ($cmd) { $candidates += $cmd.Source }
    $candidates += "$env:USERPROFILE\mat\ParseHeapDump.bat", "$env:ProgramFiles\mat\ParseHeapDump.bat", 'C:\mat\ParseHeapDump.bat'
    $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}

function ConvertFrom-Html([string]$html) {
    $t = $html -replace '(?i)<br[^>]*>', "`n" -replace '(?i)</(tr|p|div|h[1-6]|li)>', "`n" -replace '(?i)</t[dh]>', ' | ' -replace '<[^>]*>', ''
    $t = $t -replace '&nbsp;', ' ' -replace '&lt;', '<' -replace '&gt;', '>' -replace '&quot;', '"' -replace '&raquo;', '»' -replace '&#\d+;', '' -replace '&amp;', '&' -replace 'Skip to main content', ''
    ($t -split "`n" | ForEach-Object { ($_ -replace '[ \t]+', ' ').Trim() } | Where-Object { $_ -notmatch '^[ |]*$' }) -join "`n"
}

function Read-Histogram([string]$path) {
    $map = @{}
    foreach ($line in [IO.File]::ReadLines((Resolve-Path $path))) {
        if ($line -match '^\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)') { $map[$Matches[3]] = @([long]$Matches[1], [long]$Matches[2]) }
    }
    $map
}

$first = $Files[0]
if ($first -match '\.(hprof|hprof\.gz|bin)$') {
    if (-not (Test-Path $first)) { throw "ERRO: $first não encontrado" }
    $mat = Find-Mat
    if (-not $mat) {
        [Console]::Error.WriteLine(@'
Eclipse MAT não encontrado (defina MAT_HOME com a pasta que contém ParseHeapDump.bat).
- Download: https://eclipse.dev/mat/download/ (standalone; MAT 1.17+ requer Java 21+).
- Ajuste a memória em MemoryAnalyzer.ini (-Xmx maior que o heap analisado, ex.: -Xmx8g).
- Alternativa sem MAT: com a aplicação rodando, colete 2-3 histogramas espaçados no tempo
    jcmd <pid> GC.class_histogram > histo-HHMMSS.txt
  e rode este script sobre eles para ver o crescimento por classe.
'@)
        exit 3
    }
    $heap = (Resolve-Path $first).Path
    $base = $heap -replace '\.[^.\\]+$', ''
    $out = "${base}_mat"
    [Console]::Error.WriteLine("Rodando MAT headless ($mat) — pode levar vários minutos e exige memória ~ tamanho do heap...")
    & $mat $heap 'org.eclipse.mat.api:suspects' 'org.eclipse.mat.api:overview' 'org.eclipse.mat.api:top_components' 2>&1 | ForEach-Object { [Console]::Error.WriteLine($_) }
    New-Item -ItemType Directory -Force $out | Out-Null
    $zips = @('Leak_Suspects', 'System_Overview', 'Top_Components') | ForEach-Object { "${base}_$_.zip" } | Where-Object { Test-Path $_ }
    if (-not $zips) { throw 'ERRO: MAT não gerou os relatórios .zip ao lado do heap' }
    foreach ($z in $zips) {
        $name = ([IO.Path]::GetFileNameWithoutExtension($z)) -replace ('^' + [regex]::Escape([IO.Path]::GetFileName($base)) + '_'), ''
        $dir = Join-Path $out $name
        Expand-Archive -Path $z -DestinationPath $dir -Force
        $pages = @(Join-Path $dir 'index.html') + @(Get-ChildItem (Join-Path $dir 'pages') -Filter *.html -ErrorAction SilentlyContinue | ForEach-Object FullName)
        ($pages | Where-Object { Test-Path $_ } | ForEach-Object { ConvertFrom-Html ([IO.File]::ReadAllText($_)) }) -join "`n" |
            Set-Content -Encoding utf8 (Join-Path $out "$name.txt")
    }
    "# Relatórios do MAT (texto) em $out"
    Get-ChildItem $out -Filter *.txt | ForEach-Object { "- $($_.FullName) ($((Get-Content $_.FullName).Count) linhas)" }
    ''
    '## Leak Suspects (início)'
    $ls = Join-Path $out 'Leak_Suspects.txt'
    if (Test-Path $ls) { Get-Content $ls -TotalCount 80 } else { '(sem Leak Suspects)' }
    exit 0
}

$histos = @()
foreach ($f in $Files) {
    if (-not (Test-Path $f)) { throw "ERRO: $f não encontrado" }
    $h = Read-Histogram $f
    if (-not $h.Count) { [Console]::Error.WriteLine("ERRO: $f não parece um histograma (jcmd GC.class_histogram / jmap -histo)"); exit 1 }
    $histos += , $h
}
$last = $histos[-1]
'# Histograma de classes'
''
"## Top $top por bytes — $($Files[-1])"
'| Classe | Instâncias | Bytes |'
'|---|---:|---:|'
$last.GetEnumerator() | Sort-Object { $_.Value[1] } -Descending | Select-Object -First $top |
    ForEach-Object { '| `{0}` | {1} | {2} |' -f $_.Key, $_.Value[0], $_.Value[1] }

if ($histos.Count -ge 2) {
    $h0 = $histos[0]
    ''
    "## Crescimento: $($Files[0]) → $($Files[-1]) (top $top por Δ bytes)"
    '| Classe | Δ instâncias | Δ bytes | Bytes no fim |'
    '|---|---:|---:|---:|'
    $last.GetEnumerator() | ForEach-Object {
        $prev = if ($h0.ContainsKey($_.Key)) { $h0[$_.Key] } else { @(0, 0) }
        [pscustomobject]@{ Class = $_.Key; DI = $_.Value[0] - $prev[0]; DB = $_.Value[1] - $prev[1]; End = $_.Value[1] }
    } | Where-Object { $_.DB -gt 0 } | Sort-Object DB -Descending | Select-Object -First $top |
        ForEach-Object { '| `{0}` | {1:+#;-#;+0} | {2:+#;-#;+0} | {3} |' -f $_.Class, $_.DI, $_.DB, $_.End }
    if ($histos.Count -ge 3) {
        ''
        'Classes que cresceram (bytes) em **todos** os intervalos consecutivos:'
        $mono = @($h0.Keys | Where-Object {
                $k = $_; $ok = $true
                for ($i = 1; $i -lt $histos.Count; $i++) {
                    if (-not $histos[$i].ContainsKey($k) -or -not $histos[$i - 1].ContainsKey($k) -or $histos[$i][$k][1] -le $histos[$i - 1][$k][1]) { $ok = $false; break }
                }
                $ok
            } | Sort-Object { $_ } -Culture 'en-US')
        "- $($mono.Count) classes; primeiras: $(($mono | Select-Object -First 15 | ForEach-Object { '`' + $_ + '`' }) -join ',')"
    }
}
