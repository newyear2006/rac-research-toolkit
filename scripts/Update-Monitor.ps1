#Requires -Version 7.4
[CmdletBinding()]
param([string]$Root = (Split-Path -Parent $PSScriptRoot))
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$Root = [IO.Path]::GetFullPath($Root)
Import-Module (Join-Path $PSScriptRoot 'RacApi.psm1') -Force
. (Join-Path $PSScriptRoot 'New-Report.ps1')
$config=Get-RacJson (Join-Path $Root 'config/monitor.json')
if ($config.schema_version -ne 1 -or $config.request_delay_seconds -lt 1 -or $config.timeout_seconds -lt 1 -or $config.max_attempts -lt 1 -or $config.max_attempts -gt 5 -or $config.max_retry_wait_seconds -lt 10) { throw 'Invalid monitor configuration.' }
$ids=[System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
foreach ($c in $config.collections) {
    if ($c.id -cnotmatch '^[A-Za-z0-9]+$' -or [string]::IsNullOrWhiteSpace($c.name) -or -not $ids.Add($c.id)) { throw 'Invalid or duplicate collection configuration.' }
}
$started=[DateTimeOffset]::UtcNow
$runId=$started.ToString('yyyy-MM-dd_HHmmssfff')+'_UTC'
$year=$started.ToString('yyyy')
$dataDir=Join-Path $Root 'data'
$latestPath=Join-Path $dataDir 'latest.json'
$previous=$null
if (Test-Path -LiteralPath $latestPath) { $previous=Get-RacJson $latestPath }
elseif (Test-Path -LiteralPath (Join-Path $dataDir 'baseline/2026-12-17.json')) { $previous=Get-RacJson (Join-Path $dataDir 'baseline/2026-12-17.json') }
$stage=Join-Path $Root ".monitor-work/$runId"
$snapshotDir=Join-Path $dataDir "snapshots/$runId"
$reportDir=Join-Path $Root "reports/$year"
$reportName="${runId}_RAC_Monitor.md"
$reportPath=Join-Path $reportDir $reportName
$log=Join-Path $stage 'requests.jsonl'
New-Item -ItemType Directory -Path $stage -Force | Out-Null
$handler=[System.Net.Http.HttpClientHandler]::new()
$handler.AllowAutoRedirect=$false
$client=[System.Net.Http.HttpClient]::new($handler)
$client.Timeout=[TimeSpan]::FromSeconds($config.timeout_seconds)
$client.DefaultRequestHeaders.UserAgent.ParseAdd('rac-research-toolkit/0.1.0 (independent research; monthly monitor)')
$client.DefaultRequestHeaders.Accept.ParseAdd('application/json')
try {
    Copy-Item -LiteralPath (Join-Path $Root 'config/monitor.json') -Destination (Join-Path $stage 'config.json')
    $facetData=Invoke-RacJson -Client $client -Url 'https://api.rockarch.org/facets' -Destination (Join-Path $stage 'facets.json') -Log $log -Config $config
    $facets=Measure-RacFacets $facetData
    $collections=[System.Collections.Generic.List[object]]::new()
    $events=[System.Collections.Generic.List[object]]::new()
    $compared=[System.Collections.Generic.List[string]]::new()
    foreach ($c in $config.collections) {
        Write-Host "Measuring $($c.name) ($($c.id))"
        $file="minimap_$($c.id).json"
        $raw=Invoke-RacJson -Client $client -Url "https://api.rockarch.org/collections/$($c.id)/minimap" -Destination (Join-Path $stage $file) -Log $log -Config $config
        $measure=Measure-RacCollection $raw $c.id $c.name
        $measure['observed_utc']=[DateTimeOffset]::UtcNow.ToString('o')
        $collections.Add($measure)
        if ($null -ne $previous -and $previous.source -eq 'automated_api' -and @($previous.collections | Where-Object { $_.id -ceq $c.id }).Count -eq 1) {
            $oldPath=Join-Path $dataDir "snapshots/$($previous.run_id)/$file"
            $oldRaw=Get-RacJson $oldPath
            $null=Measure-RacCollection $oldRaw $c.id $c.name
            foreach ($e in @(Compare-RacCollection $oldRaw $raw $c.id)) { $events.Add($e) }
            $compared.Add($c.id)
        }
    }
    $commit='not available'
    if (Get-Command git -ErrorAction SilentlyContinue) {
        $revision=& git -C $Root rev-parse HEAD 2>$null
        if ($LASTEXITCODE -eq 0) { $commit=[string]$revision }
    }
    if ($commit -eq 'not available' -and $env:GITHUB_SHA) { $commit=$env:GITHUB_SHA }
    $priorId=$null
    if ($null -ne $previous) { $priorId=$previous.run_id }
    $summary=[ordered]@{schema_version=1;toolkit_version='0.1.0';source='automated_api';run_id=$runId;started_utc=$started.ToString('o');finished_utc=[DateTimeOffset]::UtcNow.ToString('o');code_commit=$commit;previous_run_id=$priorId;facets=$facets;collections=$collections.ToArray();compared_collection_ids=$compared.ToArray()}
    Write-RacJson $summary (Join-Path $stage 'summary.json')
    Write-RacJson ($events.ToArray()) (Join-Path $stage 'changes.json')
    New-RacReport -Current $summary -Previous $previous -Events ($events.ToArray()) -Path (Join-Path $stage $reportName)
    # Publish only after all responses and the report have passed validation.
    if ((Test-Path -LiteralPath $snapshotDir) -or (Test-Path -LiteralPath $reportPath)) { throw 'Run ID collision.' }
    New-Item -ItemType Directory -Path (Split-Path -Parent $snapshotDir),$reportDir -Force | Out-Null
    Move-Item -LiteralPath $stage -Destination $snapshotDir
    Move-Item -LiteralPath (Join-Path $snapshotDir $reportName) -Destination $reportPath
    $nextLatest=Join-Path $dataDir "latest.$runId.tmp"
    Copy-Item -LiteralPath (Join-Path $snapshotDir 'summary.json') -Destination $nextLatest
    [IO.File]::Move($nextLatest,$latestPath,$true)
    Write-Host "Report: $reportPath"
} catch {
    # Failed collection/schema requests do not replace the previous successful snapshot.
    # CI intentionally does not commit anything on a failed run.
    if (Test-Path -LiteralPath $stage) {
        $_.ToString() | Set-Content -LiteralPath (Join-Path $stage 'error.txt') -Encoding utf8
        Write-Warning "Diagnostic files: $stage"
    }
    throw
} finally {
    $client.Dispose()
}
