#Requires -Version 7.4
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Import-Module (Join-Path $root 'scripts/RacApi.psm1') -Force
. (Join-Path $root 'scripts/New-Report.ps1')
function Assert-Equal($Actual,$Expected,[string]$Label) {
    if ($Actual -cne $Expected) { throw "FAIL $Label : expected [$Expected], got [$Actual]" }
}
function Assert-Throws([scriptblock]$Block,[string]$Label) {
    $threw=$false
    try { & $Block | Out-Null } catch { $threw=$true }
    if (-not $threw) { throw "FAIL $Label : expected exception" }
}
$facetData='{"online":{"doc_count":23902},"format":[{"key":"documents","doc_count":675413},{"key":"photographs","doc_count":33360},{"key":"moving image","doc_count":5230},{"key":"audio","doc_count":4257}],"min_date":{"value":1004},"max_date":{"value":2974}}' | ConvertFrom-Json -AsHashtable
$facets=Measure-RacFacets $facetData
Assert-Equal $facets.online_records 23902 'online count above 10,000'
Assert-Equal $facets.format_assignments 718260 'format sum'
$previous='{"total":3,"total_hits":3,"hits":[{"uri":"/objects/AbC","title":"Old | title","online":false},{"uri":"/objects/abc","title":"Other","online":true},{"uri":"/collections/Z","title":"Series","online":true}]}' | ConvertFrom-Json -AsHashtable
$current='{"total":3,"total_hits":3,"hits":[{"uri":"/objects/AbC","title":"New | title","online":true},{"uri":"/objects/New","title":"New object","online":false},{"uri":"/collections/Z","title":"Series","online":false}]}' | ConvertFrom-Json -AsHashtable
$old=Measure-RacCollection $previous 'test1' 'Fixture'
$new=Measure-RacCollection $current 'test1' 'Fixture'
Assert-Equal $old.objects 2 'case-sensitive distinct objects'
Assert-Equal $old.online_collections 1 'online collection tracked separately'
Assert-Equal $old.online_quote_percent 50 'coverage excludes collections'
Assert-Equal $new.online_quote_percent 50 'coverage unchanged despite events'
$events=@(Compare-RacCollection $previous $current 'test1')
Assert-Equal $events.Count 5 'event count'
foreach ($kind in @('NEW_IN_SCOPE','MISSING_FROM_SCOPE','BECAME_ONLINE','NO_LONGER_ONLINE','TITLE_CHANGED')) {
    Assert-Equal (@($events | Where-Object { $_.event -ceq $kind }).Count) 1 $kind
}
Assert-Throws { Measure-RacCollection @{total=4;total_hits=3;hits=$current.hits} 'x' 'x' } 'mismatched totals'
Assert-Throws { Measure-RacCollection @{total=2;total_hits=2;hits=@($current.hits[0],$current.hits[0])} 'x' 'x' } 'duplicates'
Assert-Throws { Measure-RacCollection @{total=1;total_hits=1;hits=@(@{uri='/objects/a';title='A';online='true'})} 'x' 'x' } 'non-Boolean status'
Assert-Throws { Measure-RacCollection @{total=1;total_hits=1;hits=@(@{uri='/unknown/a';title='A';online=$true})} 'x' 'x' } 'unknown URI type'
$empty=Measure-RacCollection @{total=0;total_hits=0;hits=@()} 'x' 'x'
Assert-Equal $empty.objects 0 'empty scope'
if ($null -ne $empty.online_quote_percent) { throw 'FAIL zero denominator' }
# Prove the validator itself has no 10,000-item cap using synthetic data only.
$big=@(for ($i=0;$i -lt 10001;$i++) { @{uri="/objects/fixture$i";title='Synthetic';online=$true} })
$large=Measure-RacCollection @{total=10001;total_hits=10001;hits=$big} 'x' 'x'
Assert-Equal $large.online_objects 10001 'synthetic large collection'
$temp=Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    $baseline=Get-RacJson (Join-Path $root 'data/baseline/2026-12-17.json')
    Assert-Equal $baseline.facets.online_records 23902 'manual baseline'
    $summary=[ordered]@{started_utc='2027-01-01T04:23:00Z';finished_utc='2027-01-01T04:24:00Z';run_id='synthetic';toolkit_version='0.1.1';code_commit='test';facets=$facets;collections=@($new);compared_collection_ids=@('test1');source='automated_api'}
    $prior=[ordered]@{started_utc='2026-12-17';run_id='synthetic-old';source='automated_api';facets=$facets;collections=@($old)}
    $report=Join-Path $temp 'report.md'
    New-RacReport -Current $summary -Previous $prior -Events $events -Path $report
    $text=Get-Content -LiteralPath $report -Raw
    if ($text -notmatch '23,902' -or $text -notmatch 'TITLE_CHANGED' -or $text -notmatch 'New &#124; title') { throw 'FAIL report output' }
    New-RacReport -Current $summary -Previous $baseline -Events @() -Path $report
    Write-RacJson @() (Join-Path $temp 'empty.json')
    Assert-Equal (Get-Content -LiteralPath (Join-Path $temp 'empty.json') -Raw).Trim() '[]' 'empty changes JSON'
} finally { Remove-Item -LiteralPath $temp -Recurse -Force }
# Exercise the real request function with module-local fixtures: no network or sleep.
$module = Get-Module RacApi
& $module {
    function script:Invoke-WebRequest {
        [CmdletBinding()]
        param($Uri,$Method,[switch]$SkipHttpErrorCheck,$MaximumRedirection,$MaximumRetryCount,$ConnectionTimeoutSeconds,$OperationTimeoutSeconds)
        $script:fixtureCalls++
        if (-not $SkipHttpErrorCheck -or $MaximumRedirection -ne 0 -or $MaximumRetryCount -ne 0 -or $Method -ne 'Get') { throw 'FAIL request policy' }
        if ($script:fixtureQueue.Count -eq 0) { throw 'FAIL unexpected request' }
        $item = $script:fixtureQueue.Dequeue()
        $stream = [IO.MemoryStream]::new([Text.Encoding]::UTF8.GetBytes($item.body))
        [pscustomobject]@{StatusCode=$item.status;Headers=$item.headers;Content=$item.body;RawContentStream=$stream}
    }
    function script:Start-Sleep { param($Seconds) $script:fixtureWaits.Add([int]$Seconds) }
}
$transportTemp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $transportTemp | Out-Null
try {
    $cfg = @{request_delay_seconds=5;timeout_seconds=60;max_attempts=3;max_retry_wait_seconds=120}
    $url = 'https://api.rockarch.org/facets'
    $body = "{`"online`":{`"doc_count`":23902}}`n"
    $ok = @{status=200;headers=@{'Content-Type'='application/json'};body=$body}
    $denied = @{status=403;headers=@{Server='awselb/2.0';'Set-Cookie'='fixture-secret'};body='<html>403 Forbidden</html>'}
    $rate = @{status=429;headers=@{'Retry-After'='12'};body='rate limit'}
    $excess = @{status=503;headers=@{'Retry-After'='121'};body='temporary'}
    $invalid = @{status=200;headers=@{};body='not JSON'}
    $cases = @(
        @{name='success';responses=@($ok);calls=1;fails=$false;waits='5'},
        @{name='denied';responses=@($denied,$ok);calls=1;fails=$true;waits='5'},
        @{name='retry';responses=@($rate,$ok);calls=2;fails=$false;waits='5,12,5'},
        @{name='long-retry';responses=@($excess,$ok);calls=1;fails=$true;waits='5'},
        @{name='invalid-json';responses=@($invalid,$ok);calls=1;fails=$true;waits='5'}
    )
    foreach ($case in $cases) {
        & $module {
            param($fixtures)
            $script:fixtureQueue = [System.Collections.Generic.Queue[object]]::new()
            foreach ($item in $fixtures) { $script:fixtureQueue.Enqueue($item) }
            $script:fixtureCalls = 0
            $script:fixtureWaits = [System.Collections.Generic.List[int]]::new()
        } $case.responses
        $dest = Join-Path $transportTemp "$($case.name).json"
        $log = Join-Path $transportTemp "$($case.name).jsonl"
        $failed=$false; $result=$null
        try { $result=Invoke-RacJson -Url $url -Destination $dest -Log $log -Config $cfg } catch { $failed=$true }
        Assert-Equal $failed $case.fails "$($case.name) outcome"
        Assert-Equal (& $module { $script:fixtureCalls }) $case.calls "$($case.name) calls"
        Assert-Equal (& $module { $script:fixtureWaits -join ',' }) $case.waits "$($case.name) waits"
        if (-not $failed) {
            Assert-Equal $result.online.doc_count 23902 'fixture JSON'
            Assert-Equal ([Convert]::ToHexString([IO.File]::ReadAllBytes($dest))) ([Convert]::ToHexString([Text.Encoding]::UTF8.GetBytes($body))) 'exact response bytes'
            $last=Get-Content -LiteralPath $log | Select-Object -Last 1 | ConvertFrom-Json
            Assert-Equal $last.sha256 (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLowerInvariant() 'response hash'
        }
        if ($case.name -eq 'denied') {
            Assert-Equal (Test-Path -LiteralPath $dest) $false '403 must not save successful JSON'
            $diag=Get-RacJson "$dest.http403.attempt1.json"
            Assert-Equal $diag.status 403 '403 diagnostic status'
            Assert-Equal $diag.headers.Server 'awselb/2.0' '403 diagnostic server'
            Assert-Equal ($diag.headers.Contains('Set-Cookie')) $false 'cookie excluded'
        }
    }
} finally {
    & $module { Remove-Item Function:\Invoke-WebRequest,Function:\Start-Sleep -ErrorAction SilentlyContinue }
    Remove-Item -LiteralPath $transportTemp -Recurse -Force
}

Write-Host 'All offline monitor tests passed.'
