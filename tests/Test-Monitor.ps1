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
    $summary=[ordered]@{started_utc='2027-01-01T04:23:00Z';finished_utc='2027-01-01T04:24:00Z';run_id='synthetic';toolkit_version='0.1.0';code_commit='test';facets=$facets;collections=@($new);compared_collection_ids=@('test1');source='automated_api'}
    $prior=[ordered]@{started_utc='2026-12-17';run_id='synthetic-old';source='automated_api';facets=$facets;collections=@($old)}
    $report=Join-Path $temp 'report.md'
    New-RacReport -Current $summary -Previous $prior -Events $events -Path $report
    $text=Get-Content -LiteralPath $report -Raw
    if ($text -notmatch '23,902' -or $text -notmatch 'TITLE_CHANGED' -or $text -notmatch 'New &#124; title') { throw 'FAIL report output' }
    New-RacReport -Current $summary -Previous $baseline -Events @() -Path $report
    Write-RacJson @() (Join-Path $temp 'empty.json')
    Assert-Equal (Get-Content -LiteralPath (Join-Path $temp 'empty.json') -Raw).Trim() '[]' 'empty changes JSON'
} finally { Remove-Item -LiteralPath $temp -Recurse -Force }
Write-Host 'All offline monitor tests passed.'
