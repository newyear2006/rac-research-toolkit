#Requires -Version 7.4
[CmdletBinding()]
param([switch]$IncludeDates)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Import-Module (Join-Path $PSScriptRoot 'RacApi.psm1') -Force
$config = Get-RacJson (Join-Path $root 'config/monitor.json')
# Preserve proven transport; never switch clients. Enforce at least five seconds.
$config['request_delay_seconds'] = [Math]::Max(5,[int]$config.request_delay_seconds)
$api = 'https://api.rockarch.org'
$started = [DateTimeOffset]::UtcNow
$stamp = $started.ToString('yyyy-MM-dd_HHmmssfff_UTC')
$work = Join-Path $root ".monitor-work/extended-$stamp"
$null = New-Item -ItemType Directory -Path $work -ErrorAction Stop
$log = Join-Path $work 'requests.jsonl'
$summary = [ordered]@{
    schema_version=1; kind='extended-statistics-preview'; started_utc=$started.ToString('o');
    complete=$false; facets=$null; counts=@(); control=$null; scopes=@(); dates=@(); error=$null
}

function Read-Measurement([string]$Name,[string]$Path) {
    Write-Host "GET $Path"
    Invoke-RacJson -Url "$api$Path" -Destination (Join-Path $work "$Name.json") -Log $log -Config $config
}
function Assert-Count($Value,[string]$Name) {
    if (($Value -isnot [int] -and $Value -isnot [long]) -or $Value -lt 0) { throw "Invalid count: $Name" }
    [long]$Value
}
function Measure-ListCount([string]$Name,[string]$Path) {
    $data = Read-Measurement $Name $Path
    $count = Assert-Count $data.count $Name
    if ($data.results -isnot [array] -or $data.results.Count -ne [Math]::Min(1,$count)) { throw "Unexpected list size: $Name" }
    if ($count -gt 1 -and [string]::IsNullOrWhiteSpace([string]$data.next)) { throw "Unexpected pagination: $Name" }
    [ordered]@{name=$Name; path=$Path; count=$count; status=$(if ($count -ge 10000) {'potentially_capped'} else {'reported_below_threshold'})}
}
function Measure-FilteredMinimap($Data,[string]$Id,[string]$Name) {
    $total = Assert-Count $Data.total "$Id total"
    $hits = Assert-Count $Data.total_hits "$Id total_hits"
    if ($Data.hits -isnot [array] -or $Data.hits.Count -ne $hits -or $hits -gt $total) { throw "Filtered minimap inconsistent: $Id" }
    $seen = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $objects=0; $collections=0
    foreach ($h in $Data.hits) {
        if ($h.uri -isnot [string] -or $h.uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]+$' -or -not $seen.Add($h.uri)) { throw "Invalid or duplicate URI: $Id" }
        if ($h.online -isnot [bool] -or -not $h.online) { throw "Online filter returned non-online record: $Id" }
        if ($h.uri.StartsWith('/objects/',[StringComparison]::Ordinal)) { $objects++ } else { $collections++ }
    }
    [ordered]@{id=$Id; name=$Name; total_descendants=$total; online_descendants=$hits; online_objects=$objects; online_collections=$collections; descendant_online_percent=$(if ($total -gt 0) {100.0*$hits/$total} else {$null}); consistency_passed=$true}
}
function Format-Number($Value) {
    if ($null -eq $Value) { return 'n/a' }
    return $Value.ToString('N0',[Globalization.CultureInfo]::InvariantCulture)
}
function Format-Count($Row) {
    $v = Format-Number $Row.count
    if ($Row.status -eq 'potentially_capped') { return "≥ $v (potentially capped)" }
    return $v
}
function Format-Percent($Value) {
    if ($null -eq $Value) { return 'n/a' }
    return $Value.ToString('F4',[Globalization.CultureInfo]::InvariantCulture) + '%'
}
function Save-Summary {
    Write-RacJson $summary (Join-Path $work 'summary.json')
}

try {
    $facets = Read-Measurement 'facets' '/facets'
    $summary.facets = Measure-RacFacets $facets
    $summary.counts += Measure-ListCount 'objects-all' '/objects?limit=1'
    $summary.counts += Measure-ListCount 'objects-online' '/objects?online=true&limit=1'
    foreach ($genre in @('documents','photographs','moving image','audio')) {
        $encoded = [uri]::EscapeDataString($genre)
        $slug = $genre.Replace(' ','-')
        $summary.counts += Measure-ListCount "online-$slug" "/objects?online=true&genre=$encoded&limit=1"
    }
    # Compare filtered and unfiltered RG12 in the same run before trusting larger scopes.
    $id = 'iqYdKDR7vDiPyXDWrD9R9C'
    $all = Read-Measurement 'rg12-all' "/collections/$id/minimap"
    $expected = Measure-RacCollection $all $id "RG 12 - Officers' Diaries"
    $filtered = Read-Measurement 'rg12-online' "/collections/$id/minimap?online=true"
    $observed = Measure-FilteredMinimap $filtered $id "RG 12 - Officers' Diaries"
    $set = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($h in $all.hits) { if ($h.online) { $null = $set.Add($h.uri) } }
    $matches = $set.SetEquals([string[]]@($filtered.hits | ForEach-Object { $_.uri }))
    $summary.control = [ordered]@{unfiltered=$expected; filtered=$observed; identical_online_uri_sets=$matches; passed=($matches -and $expected.total -eq $observed.total_descendants -and $expected.online_objects -eq $observed.online_objects -and $expected.online_collections -eq $observed.online_collections)}
    if (-not $summary.control.passed) { throw 'RG12 online-filter control failed; not querying larger scopes. Catalogue may have changed between requests.' }
    foreach ($scope in @(
        @{id='WY7fpswEV3oLhyjiArpHES'; name='Rockefeller Foundation records'; slug='rf'},
        @{id='2HnhFZfibK6SVVu86skz3k'; name='Ford Foundation records'; slug='ford'},
        @{id='iNo7dbyWw2GwSwKsC3nDj3'; name='Social Science Research Council records'; slug='ssrc'}
    )) {
        $data = Read-Measurement "$($scope.slug)-online" "/collections/$($scope.id)/minimap?online=true"
        $summary.scopes += Measure-FilteredMinimap $data $scope.id $scope.name
    }
    if ($IncludeDates) {
        $summary.dates += Measure-ListCount 'start-before-1900' '/objects?online=true&start_date__lt=1900&limit=1'
        for ($year=1900; $year -lt 2000; $year+=10) {
            $end = $year+10
            $summary.dates += Measure-ListCount "start-$year-$($end-1)" "/objects?online=true&start_date__gte=$year&start_date__lt=$end&limit=1"
        }
        $summary.dates += Measure-ListCount 'start-2000-or-later' '/objects?online=true&start_date__gte=2000&limit=1'
    }
    $summary.complete=$true
} catch {
    $summary.error=$_.Exception.Message
    throw
} finally {
    $summary['finished_utc']=[DateTimeOffset]::UtcNow.ToString('o')
    Save-Summary
}

$lines = [System.Collections.Generic.List[string]]::new()
$lines.Add('# RAC Extended Statistics — preview')
$lines.Add('')
$lines.Add("Observation started (UTC): $($summary.started_utc)")
$lines.Add('')
$lines.Add('Successful experimental measurement; not part of the production time series.')
$lines.Add('')
$lines.Add("Global facet online records: **$(Format-Number $summary.facets.online_records)**")
$lines.Add('')
$lines.Add('| Object-list measurement | Reported count |')
$lines.Add('|---|---:|')
foreach ($r in $summary.counts) { $lines.Add("| $($r.name) | $(Format-Count $r) |") }
$lines.Add('')
$lines.Add('Counts below 10,000 are reported API values, not independently verified totals. Values at or above 10,000 may be capped. Media categories may overlap or omit uncategorised records; do not sum them to obtain a unique-object total.')
$lines.Add('')
$lines.Add('## RG12 filtered minimap control')
$lines.Add('')
$lines.Add("Identical sets of online URIs: **$($summary.control.identical_online_uri_sets)**; control passed: **$($summary.control.passed)**.")
$lines.Add('')
$lines.Add('## Large collection scopes')
$lines.Add('')
$lines.Add('| Scope | All descendants | Online descendants | Online objects | Online collections | Descendant online share |')
$lines.Add('|---|---:|---:|---:|---:|---:|')
foreach ($s in $summary.scopes) {
    $lines.Add("| [$($s.name)](https://dimes.rockarch.org/collections/$($s.id)) | $(Format-Number $s.total_descendants) | $(Format-Number $s.online_descendants) | $(Format-Number $s.online_objects) | $(Format-Number $s.online_collections) | $(Format-Percent $s.descendant_online_percent) |")
}
$lines.Add('')
$lines.Add('Denominators include subordinate collections and objects, not just objects. Scope totals must not be added without an overlap check. The filtered response validates its own returned hits, not the completeness of an unfiltered large-scope inventory.')
if ($IncludeDates) {
    $lines.Add('')
    $lines.Add('## Start-year ranges (online objects)')
    $lines.Add('')
    $lines.Add('| Range | Reported count |')
    $lines.Add('|---|---:|')
    foreach ($r in $summary.dates) { $lines.Add("| $($r.name) | $(Format-Count $r) |") }
    $lines.Add('')
    $lines.Add('These are indexed start-year filters, not document creation dates or interval-overlap counts. Multiple dates, broad ranges, missing dates and filter semantics may affect results. Do not sum these buckets to obtain a total.')
}
$lines.Add('')
$lines.Add('Sources: [RAC API documentation](https://docs.rockarch.org/argo-docs/use-api/) and [Argo source](https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/views.py). Raw responses and SHA-256 request logs accompany this report.')
$report = Join-Path $work "${stamp}_RAC_Extended_Statistics_preview.md"
$lines | Set-Content -LiteralPath $report -Encoding utf8
if ($env:GITHUB_STEP_SUMMARY) { $lines | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY -Encoding utf8 }
Write-Host "Preview report: $report"
