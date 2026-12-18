#Requires -Version 7.4
[CmdletBinding()]
param([switch]$SkipSearchProbe, [switch]$SelfTest)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Import-Module (Join-Path $PSScriptRoot 'RacApi.psm1') -Force

function New-UriSet {
    # Do not let PowerShell enumerate an empty set into $null.
    return ,([System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal))
}
function Assert-Count($Value,[string]$Label) {
    if (($Value -isnot [int] -and $Value -isnot [long]) -or $Value -lt 0) { throw "Invalid count: $Label" }
    return [long]$Value
}
function Assert-Record($Record,[string]$Label) {
    if ($Record.uri -isnot [string] -or $Record.uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]+$' -or
        $Record.online -isnot [bool] -or $Record.title -isnot [string]) { throw "Invalid record: $Label" }
}
function Measure-OnlineMap($Data,[string]$Label) {
    $total = Assert-Count $Data.total "$Label total"
    $hits = Assert-Count $Data.total_hits "$Label total_hits"
    if ($Data.hits -isnot [array] -or $Data.hits.Count -ne $hits -or $hits -gt $total) { throw "Inconsistent Minimap: $Label" }
    $seen = New-UriSet
    $objects = 0; $collections = 0
    foreach ($h in $Data.hits) {
        Assert-Record $h $Label
        if (-not $h.online -or -not $seen.Add($h.uri)) { throw "Offline or duplicate hit: $Label" }
        if ($h.uri.StartsWith('/objects/',[StringComparison]::Ordinal)) { $objects++ } else { $collections++ }
    }
    return [ordered]@{total=$total; online=$hits; objects=$objects; collections=$collections; share_percent=$(if ($total -gt 0) {100.0*$hits/$total} else {$null})}
}
function Add-Membership($Map,[string]$Uri,[string]$Scope) {
    if (-not $Map.ContainsKey($Uri)) { $Map.Add($Uri,(New-UriSet)) }
    $null = $Map[$Uri].Add($Scope)
}
function Compare-Union($Parent,$Membership) {
    $parentSet = New-UriSet
    foreach ($h in $Parent.hits) { $null = $parentSet.Add($h.uri) }
    $missing = @($parentSet | Where-Object { -not $Membership.ContainsKey($_) } | Sort-Object -CaseSensitive)
    $extra = @($Membership.Keys | Where-Object { -not $parentSet.Contains($_) } | Sort-Object -CaseSensitive)
    $overlap = @($Membership.Keys | Where-Object { $Membership[$_].Count -gt 1 } | Sort-Object -CaseSensitive)
    return [ordered]@{parent_unique=$parentSet.Count; union_unique=$Membership.Count; missing_from_union=$missing; extra_in_union=$extra; overlapping_uris=$overlap; matched=($missing.Count -eq 0 -and $extra.Count -eq 0 -and $overlap.Count -eq 0)}
}
if ($SelfTest) {
    $p = @{total=3;total_hits=2;hits=@(@{uri='/objects/Ab';title='A';online=$true},@{uri='/objects/ab';title='B';online=$true})}
    $m = Measure-OnlineMap $p 'fixture'
    if ($m.objects -ne 2 -or $m.online -ne 2) { throw 'Case-sensitive Minimap test failed' }
    $map = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    Add-Membership $map '/objects/Ab' 'scope1'
    Add-Membership $map '/objects/ab' 'scope2'
    if (-not (Compare-Union $p $map).matched) { throw 'Union test failed' }
    Add-Membership $map '/objects/Ab' 'scope2'
    if ((Compare-Union $p $map).matched) { throw 'Overlap test failed' }
    $null = $map.Remove('/objects/ab')
    if ((Compare-Union $p $map).missing_from_union.Count -ne 1) { throw 'Missing URI test failed' }
    $empty = Measure-OnlineMap @{total=10;total_hits=0;hits=@()} 'empty'
    if ($empty.online -ne 0) { throw 'Empty Minimap test failed' }
    $rejected=$false
    try { $null=Measure-OnlineMap @{total=1;total_hits=1;hits=@(@{uri='/objects/A';title='A';online=$false})} 'offline' } catch { $rejected=$true }
    if (-not $rejected) { throw 'Offline hit should be rejected' }
    Write-Host 'Collection discovery offline tests passed.'
    return
}

$config = Get-RacJson (Join-Path $root 'config/monitor.json')
$config['request_delay_seconds'] = [Math]::Max(5,[int]$config.request_delay_seconds)
$api = 'https://api.rockarch.org'
$rf = 'WY7fpswEV3oLhyjiArpHES'
$started = [DateTimeOffset]::UtcNow
$stamp = $started.ToString('yyyy-MM-dd_HHmmssfff_UTC')
$work = Join-Path $root ".monitor-work/discovery-$stamp"
$null = New-Item -ItemType Directory -Path $work -ErrorAction Stop
$log = Join-Path $work 'requests.jsonl'
$summary = [ordered]@{schema_version=1;kind='collection-discovery-preview';started_utc=$started.ToString('o');finished_utc=$null;complete=$false;error=$null;global_online_before=$null;global_online_after=$null;rf=$null;children_count=$null;children=@();reconciliation=$null;search_probe=$null;request_count=0}
$members = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
function Read-Measurement([string]$Name,[string]$Path) {
    $summary.request_count++
    Write-Host "GET $Path"
    Invoke-RacJson -Url "$api$Path" -Destination (Join-Path $work "$Name.json") -Log $log -Config $config
}
function Escape-Cell($Value) {
    if ($null -eq $Value) { return 'n/a' }
    return [System.Net.WebUtility]::HtmlEncode([string]$Value).Replace('|','&#124;').Replace("`r",' ').Replace("`n",' ')
}
function Write-DiscoveryReport {
    $lines = [System.Collections.Generic.List[string]]::new()
    $lines.Add('# RAC Collection Discovery (preview)')
    $lines.Add('')
    $lines.Add("Observation window (UTC): $($summary.started_utc) to $($summary.finished_utc)")
    $lines.Add("Completed: $($summary.complete); logical API calls: $($summary.request_count)")
    if ($summary.error) { $lines.Add("Error: $(Escape-Cell $summary.error)") }
    $lines.Add('')
    $lines.Add("Global online facet before / after: $(Escape-Cell $summary.global_online_before) / $(Escape-Cell $summary.global_online_after)")
    if ($null -ne $summary.rf) { $lines.Add("RF: $($summary.rf.total) descendants, $($summary.rf.objects) online objects, $($summary.rf.collections) online collections.") }
    $lines.Add('')
    $lines.Add('## Direct RF children')
    $lines.Add('')
    $lines.Add('| Title | Type | Descendants (excluding child itself) | Online objects (descendants) | Online collections (descendants) | Child itself online |')
    $lines.Add('|---|---|---:|---:|---:|---|')
    foreach ($r in @($summary.children | Sort-Object -Property @{Expression={$_.online_objects};Descending=$true},title)) {
        $lines.Add("| [$(Escape-Cell $r.title)](https://dimes.rockarch.org$($r.uri)) | $($r.type) | $($r.total_descendants) | $($r.online_objects) | $($r.online_collections) | $($r.child_online) |")
    }
    $lines.Add('')
    $lines.Add('Counts refer to descendants, not the child itself. Direct online children are included separately in URI reconciliation. Denominators include collections; no object-only coverage is inferred.')
    if ($null -ne $summary.reconciliation) {
        $r=$summary.reconciliation
        $lines.Add('')
        $lines.Add('## RF union reconciliation')
        $lines.Add('')
        $lines.Add("- Parent unique online URIs: $($r.parent_unique)")
        $lines.Add("- Child union unique online URIs: $($r.union_unique)")
        $lines.Add("- Missing / extra / overlapping URIs: $($r.missing_from_union.Count) / $($r.extra_in_union.Count) / $($r.overlapping_uris.Count)")
        $lines.Add("- Exact set match without overlap: $($r.matched)")
        $lines.Add('A mismatch is an observed discrepancy, not proof of missing digitization. The API is not an atomic snapshot.')
    }
    $lines.Add('')
    $lines.Add('## Global grouped-search probe')
    if ($null -ne $summary.search_probe) {
        $s=$summary.search_probe
        $lines.Add('')
        $lines.Add("Reported count: $(Escape-Cell $s.reported_count); returned rows: $($s.returned_rows); next page present: $($s.has_next)")
        $lines.Add('')
        $lines.Add('| Title | Raw group URI / identifier | Reported hit count | Reported online hit count |')
        $lines.Add('|---|---|---:|---:|')
        foreach ($g in $s.groups) { $lines.Add("| $(Escape-Cell $g.title) | $(Escape-Cell $g.uri) | $(Escape-Cell $g.hit_count) | $(Escape-Cell $g.online_hit_count) |") }
        $lines.Add('')
        $lines.Add('The collapsed-search count is not an exact object total. No group identifiers are assumed to be collection IDs and no additional scopes are fetched from this probe.')
    } else { $lines.Add('Not completed or explicitly skipped.') }
    $lines.Add('')
    $lines.Add('Raw JSON and SHA-256 request log are included in the artifact. No documents or PDFs downloaded. No repository write-back.')
    $report = Join-Path $work 'report.md'
    $lines | Set-Content -LiteralPath $report -Encoding utf8
    if ($env:GITHUB_STEP_SUMMARY) { Get-Content -LiteralPath $report -Raw | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY -Encoding utf8 }
}
try {
    $f=Read-Measurement 'facets-before' '/facets'
    $summary.global_online_before=Assert-Count $f.online.doc_count 'online.doc_count before'
    $parent=Read-Measurement 'rf-online' "/collections/$rf/minimap?online=true"
    $summary.rf=Measure-OnlineMap $parent 'RF'
    $children=Read-Measurement 'rf-children' "/collections/$rf/children?limit=100"
    $count=Assert-Count $children.count 'RF direct children'
    if ($children.results -isnot [array] -or $count -ne $children.results.Count -or $count -gt 100 -or -not [string]::IsNullOrWhiteSpace([string]$children.next)) { throw 'RF children not fully returned within single-page safety budget; inspect raw data.' }
    $summary.children_count=$count
    $seen=New-UriSet
    foreach ($c in $children.results) {
        Assert-Record $c 'RF direct child'
        if (-not $seen.Add($c.uri)) { throw "Duplicate direct child: $($c.uri)" }
        if ($c.uri -ceq "/collections/$rf") { throw 'Parent returned as own child' }
        if ($c.online) { Add-Membership $members $c.uri $c.uri }
        $type=($c.uri -split '/')[1]
        if ($type -ceq 'collections') {
            $id=($c.uri -split '/')[-1]
            $d=Read-Measurement "rf-child-$id" "$($c.uri)/minimap?online=true"
            $m=Measure-OnlineMap $d $c.uri
            foreach ($h in $d.hits) {
                if ($h.uri -ceq $c.uri) { throw "Child included in own Minimap: $($c.uri)" }
                Add-Membership $members $h.uri $c.uri
            }
        } else { $m=@{total=0;objects=0;collections=0;online=0;share_percent=$null} }
        $summary.children += [ordered]@{uri=$c.uri;title=$c.title;type=$type;child_online=$c.online;total_descendants=$m.total;online_descendants=$m.online;online_objects=$m.objects;online_collections=$m.collections;descendant_online_percent=$m.share_percent}
    }
    $summary.reconciliation=Compare-Union $parent $members
    if (-not $summary.reconciliation.matched) { Write-Warning 'RF online URI reconciliation differs; inspect summary before drawing conclusions.' }
    $f=Read-Measurement 'facets-after' '/facets'
    $summary.global_online_after=Assert-Count $f.online.doc_count 'online.doc_count after'
    if ($summary.global_online_before -ne $summary.global_online_after) { Write-Warning 'Global online count changed within the observation window.' }
    if (-not $SkipSearchProbe) {
        $s=Read-Measurement 'search-online-page1' '/search?online=true&limit=50'
        if ($s.results -isnot [array] -or $s.results.Count -gt 50) { throw 'Unexpected search results shape' }
        $groups=@(foreach ($g in $s.results) {
            [ordered]@{title=$g['title'];uri=$g['uri'];category=$g['category'];hit_count=$g['hit_count'];online_hit_count=$g['online_hit_count']}
        })
        $summary.search_probe=[ordered]@{reported_count=(Assert-Count $s.count 'search count');returned_rows=$groups.Count;has_next=(-not [string]::IsNullOrWhiteSpace([string]$s.next));groups=$groups}
    }
    $summary.complete=$true
} catch {
    $summary.error=$_.Exception.Message
    throw
} finally {
    $summary.finished_utc=[DateTimeOffset]::UtcNow.ToString('o')
    Write-RacJson $summary (Join-Path $work 'summary.json')
    Write-DiscoveryReport
    Write-Host "Discovery results: $work"
}
