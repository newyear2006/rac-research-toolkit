#Requires -Version 7.4
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Import-Module (Join-Path $root 'scripts/RacApi.psm1') -Force
. (Join-Path $root 'scripts/New-Report.ps1')
. (Join-Path $root 'scripts/Extended-Monitor.ps1')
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

# Extended statistics: reuse the same production validators; no network.
$all=@{total=3;total_hits=3;hits=@(
    @{uri='/objects/AbC';title='A';online=$true},
    @{uri='/objects/abc';title='B';online=$true},
    @{uri='/objects/Off';title='Offline';online=$false}
)}
$filtered=@{total=3;total_hits=2;hits=@($all.hits[0],$all.hits[1])}
Assert-Equal (Test-RacOnlineControl $all $filtered 'x' 'Fixture') $true 'online control'
$m=Measure-FilteredMinimap $filtered 'x' 'Fixture'
Assert-Equal $m.online_objects 2 'filtered object count'
Assert-Equal $m.total_descendants 3 'filtered denominator includes all descendants'
Assert-Throws { Measure-FilteredMinimap @{total=3;total_hits=1;hits=@($all.hits[2])} 'x' 'x' } 'filtered offline status'
Assert-Throws { Measure-FilteredMinimap @{total=3;total_hits=2;hits=@($all.hits[0],$all.hits[0])} 'x' 'x' } 'filtered duplicate URI'
Assert-Throws { Test-RacOnlineControl $all @{total=3;total_hits=1;hits=@($all.hits[0])} 'x' 'x' } 'filtered control mismatch'
$emptyFiltered=Measure-FilteredMinimap @{total=100000;total_hits=0;hits=@()} 'x' 'x'
Assert-Equal $emptyFiltered.online_objects 0 'large empty online scope'
Assert-Equal $emptyFiltered.descendant_online_percent 0 'large zero share'
$changed=@{total=3;total_hits=2;hits=@(@{uri='/objects/AbC';title='A changed';online=$true},@{uri='/objects/New';title='New';online=$true})}
$onlineEvents=@(Compare-RacOnlineScope $filtered $changed 'x')
Assert-Equal $onlineEvents.Count 3 'online-set event total'
foreach ($kind in @('ENTERED_ONLINE_SET','LEFT_ONLINE_SET','ONLINE_TITLE_CHANGED')) {
    Assert-Equal (@($onlineEvents | Where-Object {$_.event -ceq $kind}).Count) 1 $kind
}
$capped=Measure-ListCount @{count=10000;results=@(@{});next='next'} 'objects-all' '/objects?limit=1'
$uncapped=Measure-ListCount @{count=0;results=@();next=$null} 'online-audio' '/objects?online=true&genre=audio&limit=1'
Assert-Equal $capped.status 'potentially_capped' 'threshold handling'
Assert-Equal $uncapped.status 'reported_below_threshold' 'zero count handling'
Assert-Throws { Measure-ListCount @{count=2;results=@();next='next'} 'x' '/objects?limit=1' } 'inconsistent list'
$reportTemp=Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()+'.md')
try {
    $summary['extended']=[ordered]@{control_passed=$true;counts=@($capped,$uncapped);scopes=@($m);compared_scope_ids=@();event_counts=@{ENTERED_ONLINE_SET=0;LEFT_ONLINE_SET=0;ONLINE_TITLE_CHANGED=0}}
    New-RacReport -Current $summary -Previous $baseline -Events @() -Path $reportTemp
    $text=Get-Content -LiteralPath $reportTemp -Raw
    if ($text -notmatch 'potentially capped' -or $text -notmatch 'First production observation' -or $text -notmatch '66.6667%') { throw 'FAIL extended report baseline' }
    $prior['extended']=$summary.extended
    $summary.extended=[ordered]@{control_passed=$true;counts=@($capped,$uncapped);scopes=@($m);compared_scope_ids=@('x');event_counts=@{ENTERED_ONLINE_SET=1;LEFT_ONLINE_SET=1;ONLINE_TITLE_CHANGED=1}}
    New-RacReport -Current $summary -Previous $prior -Events @() -Path $reportTemp
    $text=Get-Content -LiteralPath $reportTemp -Raw
    if ($text -notmatch 'ENTERED_ONLINE_SET \| 1' -or $text -notmatch 'objects-all \| ≥ 10,000 \(potentially capped\) \| ≥ 10,000 \(potentially capped\) \| n/a') { throw 'FAIL extended comparison report' }
} finally { Remove-Item -LiteralPath $reportTemp -Force -ErrorAction SilentlyContinue }
Write-Host 'All offline monitor tests passed.' 

# Global production integration with a local fixture transport. No live RAC requests.
. (Join-Path $root 'scripts/Global-Monitor.ps1')
& {
    $tmp=Join-Path ([IO.Path]::GetTempPath()) ('rac-global-'+[guid]::NewGuid().ToString())
    $stage=Join-Path $tmp 'stage';$dataDir=Join-Path $tmp 'data'
    $null=New-Item -ItemType Directory -Path $stage,$dataDir -Force
    $rf='/collections/WY7fpswEV3oLhyjiArpHES';$child='/collections/Child';$other='/collections/Other'
    $a=@{uri='/objects/AbC';online=$true;title='A'}
    $b=@{uri='/objects/abc';online=$true;title='B'}
    $off=@{uri='/objects/Off';online=$false;title='Offline'}
    $rootRecord=@{uri=$other;online=$true;title='Other root'}
    $rfRecord=@{uri=$rf;online=$false;title='RF'}
    $childRecord=@{uri=$child;online=$false;title='Child'}
    $fixture=[System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    $fixture.Add('/search?online=true&limit=50',@{count=2;next='https://api.rockarch.org/search?limit=50&offset=50&online=true';results=@($rfRecord,$rootRecord)})
    $fixture.Add('/search?limit=50&offset=50&online=true',@{count=2;next='https://api.rockarch.org/search?limit=50&offset=100&online=true';results=@()})
    $fixture.Add($rf,$rfRecord);$fixture.Add($other,$rootRecord)
    $fixture.Add("$other/minimap?online=true",@{total=1;total_hits=1;hits=@($b)})
    $fixture.Add("$rf/children?limit=100",@{count=1;next=$null;results=@($childRecord)})
    $fixture.Add('/facets',@{online=@{doc_count=3}})
    $fixtureCallsGlobal=[System.Collections.Generic.List[string]]::new()
    function Invoke-WebRequest {throw 'Network forbidden in global fixture test'}
    function Invoke-RacJson {
        param([string]$Url,[string]$Destination,[string]$Log,$Config)
        $path=([uri]$Url).PathAndQuery
        if (-not $fixture.ContainsKey($path)) {throw "Unexpected fixture request: $path"}
        $fixtureCallsGlobal.Add($path)
        Write-RacJson $fixture[$path] $Destination
        return (Get-RacJson $Destination)
    }
    function Reset-FixtureStage {
        if (Test-Path -LiteralPath (Join-Path $stage 'global')) {Remove-Item -LiteralPath (Join-Path $stage 'global') -Recurse -Force}
        Write-RacJson @{request_delay_seconds=5} (Join-Path $stage 'config.json')
        Write-RacJson @{online=@{doc_count=3}} (Join-Path $stage 'facets.json')
        Write-RacJson @{total=3;total_hits=1;hits=@($a)} (Join-Path $stage 'online_minimap_WY7fpswEV3oLhyjiArpHES.json')
        Write-RacJson @{total=2;total_hits=2;hits=@($a,$off)} (Join-Path $stage 'minimap_Child.json')
        $fixtureCallsGlobal.Clear()
    }
    try {
        Reset-FixtureStage
        $run='2026-12-18_000000001_UTC'
        $g=Get-RacGlobalObservation $stage $dataDir $run $null
        Assert-Equal $g.assessment 'numerically_reconciled' 'global integration status'
        Assert-Equal $g.reconciliation.unique_records 3 'global record count'
        Assert-Equal $g.reconciliation.unique_objects 2 'case-sensitive objects'
        Assert-Equal $g.reconciliation.unique_collections 1 'online root counted'
        Assert-Equal $g.rf_breakdown.matched $true 'RF set and total reconciliation'
        Assert-Equal $g.request_count 7 'only necessary API requests'
        Assert-Equal $fixtureCallsGlobal.Count 7 'fixture request count'
        Assert-Equal $g.reused_response_count 3 'same-run reuse'
        Assert-Equal $g.compared $false 'no previous production snapshot'
        $inv=Get-RacJson (Join-Path $stage 'global/online-inventory.json')
        $map=Get-RacGlobalMap $inv
        Assert-Equal $map['/objects/AbC'].rf_subcollection_uris[0] $child 'RF assignment'
        Assert-Equal (Get-RacJson (Join-Path $stage 'global/online-index.min.json')).record_count 3 'compact count'
        $old=Get-RacGlobalMap $inv
        $new=Get-RacGlobalMap (Get-RacJson (Join-Path $stage 'global/online-inventory.json'))
        Assert-Equal @(Compare-RacGlobalMaps $old $new).Count 0 'no false changes'
        $new['/objects/AbC'].title='Changed';$new['/objects/AbC'].rf_subcollection_uris=@('/collections/Different')
        $new['/objects/AbC'].collection_uris=@('/collections/Different')
        $new.Remove('/objects/abc') | Out-Null
        $new.Add('/objects/New',@{title='New';collection_uris=@($other);rf_subcollection_uris=@()})
        $changes=@(Compare-RacGlobalMaps $old $new)
        Assert-Equal $changes.Count 5 'all five global event kinds'
        foreach ($kind in $g.event_counts.Keys) {Assert-Equal @($changes | Where-Object {$_.event -ceq $kind}).Count 1 $kind}
        Assert-Equal (Test-RacSameUriSet @('/collections/A','/collections/B') @('/collections/B','/collections/A')) $true 'order-independent membership'
        $current=[ordered]@{run_id=$run;extended=@{dates=@(@{name='start-1910-1919';count=10000;status='potentially_capped'})};global_inventory=$g}
        $report=Join-Path $tmp 'test.md'
        'Fixture report' | Set-Content -LiteralPath $report
        Add-RacGlobalReport $current $null $report
        $txt=Get-Content -LiteralPath $report -Raw
        if ($txt -notmatch 'numerically_reconciled' -or $txt -notmatch 'potentially capped' -or $txt -notmatch 'First production global inventory') {throw 'FAIL global report'}
        $inv.assessment='partial'
        Assert-Throws {Get-RacGlobalMap $inv} 'partial inventory rejected'
        Reset-FixtureStage
        $fixture['/facets']=@{online=@{doc_count=4}}
        Assert-Throws {Get-RacGlobalObservation $stage $dataDir $run $null} 'changing global count must stop publication'
        Assert-Equal (Test-Path -LiteralPath (Join-Path $stage 'global/online-index.min.json')) $false 'unreconciled compact index not built'
    } finally {Remove-Item -LiteralPath $tmp -Recurse -Force}
}
Write-Host 'Global production fixture tests passed.'
