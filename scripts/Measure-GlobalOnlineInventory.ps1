#Requires -Version 7.4
[CmdletBinding()]
param([switch]$SelfTest, [switch]$IncludeRfBreakdown, [string]$MonitorStage)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($MonitorStage)) {Import-Module (Join-Path $PSScriptRoot 'RacApi.psm1') -Force}
function New-Map { return ,([System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)) }
function New-Set { return ,([System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)) }
function Assert-Count($v,[string]$label) {
    if (($v -isnot [int] -and $v -isnot [long]) -or $v -lt 0) { throw "Invalid count: $label" }
    return [long]$v
}
function Assert-Record($h,[string]$label) {
    if ($h.uri -isnot [string] -or $h.uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]+$' -or $h.online -isnot [bool] -or $h.title -isnot [string]) { throw "Invalid record: $label" }
}
function Test-OnlineMap($d,[string]$scope) {
    $total=Assert-Count $d.total "$scope total"
    $count=Assert-Count $d.total_hits "$scope total_hits"
    if ($d.hits -isnot [array] -or $d.hits.Count -ne $count -or $count -gt $total) { throw "Inconsistent Minimap: $scope" }
    $seen=New-Set; $objects=0; $collections=0
    foreach ($h in $d.hits) {
        Assert-Record $h $scope
        if (-not $h.online -or $h.uri -ceq $scope -or -not $seen.Add($h.uri)) { throw "Offline, self or duplicate hit: $scope / $($h.uri)" }
        if ($h.uri.StartsWith('/objects/',[StringComparison]::Ordinal)) { $objects++ } else { $collections++ }
    }
    return [ordered]@{total=$total;online=$count;objects=$objects;collections=$collections}
}
function Get-NextSearchPath([string]$next,[int]$expectedOffset) {
    # Accept only the documented pagination link for the same query. Never chase other URLs.
    $u=[uri]::new($next,[UriKind]::Absolute)
    if ($u.Scheme -cne 'https' -or $u.Host -cne 'api.rockarch.org' -or -not $u.IsDefaultPort -or $u.UserInfo -or $u.Fragment -or $u.AbsolutePath -cne '/search') { throw 'Unexpected search pagination URL' }
    $parts=New-Map
    foreach ($p in $u.Query.TrimStart('?').Split('&')) {
        $kv=$p.Split('=',2)
        if ($kv.Count -ne 2 -or $parts.ContainsKey($kv[0])) { throw 'Invalid search pagination query' }
        $parts.Add($kv[0],$kv[1])
    }
    if ($parts.Count -ne 3 -or -not $parts.ContainsKey('limit') -or -not $parts.ContainsKey('online') -or -not $parts.ContainsKey('offset') -or $parts['limit'] -cne '50' -or $parts['online'] -cne 'true' -or $parts['offset'] -cne [string]$expectedOffset) { throw 'Search pagination changed query or offset' }
    return $u.PathAndQuery
}
function Add-Observation($map,$record,[string]$scope,[string]$source) {
    Assert-Record $record $source
    if (-not $record.online) { throw 'Cannot index an offline record' }
    $uri=$record.uri
    if (-not $map.ContainsKey($uri)) {
        $map.Add($uri,[ordered]@{uri=$uri;id=($uri.Split('/')[-1]);type=($uri.Split('/')[1]);online=$true;titles=(New-Set);scopes=(New-Set);sources=(New-Set);rf_subcollections=(New-Set)})
    }
    $r=$map[$uri]
    $null=$r.titles.Add($record.title); $null=$r.scopes.Add($scope); $null=$r.sources.Add($source)
}
function Get-SortedStrings($values) {
    [string[]]$a=@($values | ForEach-Object { [string]$_ })
    [Array]::Sort($a,[StringComparer]::Ordinal)
    return ,$a
}
function Get-IndexRows($map) {
    foreach ($uri in (Get-SortedStrings $map.Keys)) {
        $r=$map[$uri]; $titles=Get-SortedStrings $r.titles
        [ordered]@{uri=$uri;id=$r.id;type=$r.type;online=$true;title=$(if ($titles.Count -eq 1) {$titles[0]} else {$null});observed_titles=$titles;collection_uris=(Get-SortedStrings $r.scopes);rf_subcollection_uris=(Get-SortedStrings $r.rf_subcollections);source_files=(Get-SortedStrings $r.sources)}
    }
}
function Get-Reconciliation($map,$before,$after) {
    $objects=0; $collections=0; $overlaps=0; $conflicts=0
    foreach ($r in $map.Values) {
        if ($r.type -ceq 'objects') {$objects++} else {$collections++}
        if ($r.scopes.Count -gt 1) {$overlaps++}
        if ($r.titles.Count -gt 1) {$conflicts++}
    }
    return [ordered]@{unique_records=$map.Count;unique_objects=$objects;unique_collections=$collections;multi_scope_uris=$overlaps;title_conflicts=$conflicts;facet_minus_inventory_before=$(if ($null -ne $before) {$before-$map.Count} else {$null});facet_minus_inventory_after=$(if ($null -ne $after) {$after-$map.Count} else {$null});facet_stable=($null -ne $before -and $null -ne $after -and $before -eq $after);count_match=($null -ne $before -and $null -ne $after -and $before -eq $after -and $after -eq $map.Count)}
}
if ($SelfTest) {
    $m=New-Map
    $a=@{uri='/objects/Ab';title='A';online=$true}
    $b=@{uri='/objects/ab';title='B';online=$true}
    $c=@{uri='/collections/C';title='C';online=$true}
    $d=@{total=4;total_hits=2;hits=@($a,$b)}
    if ((Test-OnlineMap $d '/collections/R').objects -ne 2) {throw 'Minimap fixture failed'}
    if ((Test-OnlineMap @{total=1;total_hits=0;hits=@()} '/collections/R').online -ne 0) {throw 'Empty fixture failed'}
    Add-Observation $m $a '/collections/R' 'r.json'
    Add-Observation $m $b '/collections/R' 'r.json'
    Add-Observation $m $a '/collections/S' 's.json'
    Add-Observation $m $c '/collections/C' 'c.json'
    $r=Get-Reconciliation $m 3 3
    if (-not $r.count_match -or $r.unique_objects -ne 2 -or $r.unique_collections -ne 1 -or $r.multi_scope_uris -ne 1) {throw 'Reconciliation fixture failed'}
    if ((Get-Reconciliation $m 3 4).count_match) {throw 'Changing facet fixture failed'}
    if ((Get-Reconciliation $m 4 4).count_match) {throw 'Missing record fixture failed'}
    Add-Observation $m @{uri='/objects/Ab';title='Changed';online=$true} '/collections/S' 's.json'
    $rows=@(Get-IndexRows $m)
    $one=@($rows | Where-Object {$_.uri -ceq '/objects/Ab'})
    if ($rows.Count -ne 3 -or $one.Count -ne 1 -or $one[0].observed_titles.Count -ne 2 -or $null -ne $one[0].title) {throw 'Title conflict fixture failed'}
    if ((Get-NextSearchPath 'https://api.rockarch.org/search?limit=50&offset=50&online=true' 50) -notmatch 'offset=50') {throw 'Pagination fixture failed'}
    $rejected=$false
    try {$null=Get-NextSearchPath 'https://example.org/search?limit=50&offset=50&online=true' 50} catch {$rejected=$true}
    if (-not $rejected) {throw 'Foreign URL accepted'}
    $rejected=$false
    try {$null=Test-OnlineMap @{total=2;total_hits=2;hits=@($a,$a)} '/collections/R'} catch {$rejected=$true}
    if (-not $rejected) {throw 'Duplicate accepted'}
    $rejected=$false
    try {$null=Test-OnlineMap @{total=1;total_hits=1;hits=@(@{uri='/objects/Z';online=$false;title='Z'})} '/collections/R'} catch {$rejected=$true}
    if (-not $rejected) {throw 'Offline hit accepted'}
    Write-Host 'Global inventory offline self-tests passed.'
    return
}
$production=-not [string]::IsNullOrWhiteSpace($MonitorStage)
if ($production) {
    $MonitorStage=[IO.Path]::GetFullPath($MonitorStage)
    if (-not (Test-Path -LiteralPath (Join-Path $MonitorStage 'config.json') -PathType Leaf)) {throw 'Monitor stage/config missing'}
    $IncludeRfBreakdown=$true
    $config=Get-RacJson (Join-Path $MonitorStage 'config.json')
} else { $config=Get-RacJson (Join-Path $root 'config/monitor.json') }
$config['request_delay_seconds']=[Math]::Max(5,[int]$config.request_delay_seconds)
$api='https://api.rockarch.org'; $rf='/collections/WY7fpswEV3oLhyjiArpHES'
$maxPages=5; $maxGroups=100; $maxCalls=260
$started=[DateTimeOffset]::UtcNow
$stamp=$started.ToString('yyyy-MM-dd_HHmmssfff_UTC')
$work=if ($production) {Join-Path $MonitorStage 'global'} else {Join-Path $root ".monitor-work/global-inventory-$stamp"}
$null=New-Item -ItemType Directory -Path $work -ErrorAction Stop
$log=Join-Path $work 'requests.jsonl'
$groups=New-Map; $records=New-Map; $rfSet=New-Set
$summary=[ordered]@{schema_version=1;kind=$(if ($production) {'global-online-inventory-production'} else {'global-online-inventory-preview'});started_utc=$started.ToString('o');finished_utc=$null;complete=$false;error=$null;request_count=0;reused_responses=@();global_online_before=$null;global_online_after=$null;search_pages=@();search_stop_reason=$null;duplicate_group_rows=0;unsupported_groups=@();candidate_groups=0;inventoried_groups=0;scopes=@();rf_breakdown_requested=[bool]$IncludeRfBreakdown;rf_breakdown=$null;reconciliation=$null;assessment='partial'}
function Read-Measurement([string]$name,[string]$path) {
    # Reuse only byte-identical earlier responses from the SAME production stage.
    $reuse=$null
    if ($production) {
        if ($path -ceq '/facets' -and $name -ceq 'facets-before') {$reuse='facets.json'}
        elseif ($path -cmatch '^/collections/([A-Za-z0-9]+)/minimap\?online=true$') {
            $cid=$Matches[1]
            foreach ($candidate in @("online_minimap_$cid.json","online_control_$cid.json")) {
                if (Test-Path -LiteralPath (Join-Path $MonitorStage $candidate) -PathType Leaf) {$reuse=$candidate;break}
            }
        }
    }
    if ($reuse) {
        $source=Join-Path $MonitorStage $reuse
        $target=Join-Path $work "$name.json"
        Copy-Item -LiteralPath $source -Destination $target
        $summary.reused_responses += [ordered]@{file="$name.json";source="../$reuse";url="$api$path";sha256=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant();mode='exact_response_copy'}
        Write-Host "Reuse $reuse for $path"
        return (Get-RacJson $target)
    }
    if ($summary.request_count -ge $maxCalls) {throw 'Logical request budget exhausted'}
    $summary.request_count++
    Write-Host "GET $path"
    Invoke-RacJson -Url "$api$path" -Destination (Join-Path $work "$name.json") -Log $log -Config $config
}
function Escape-Cell($v) {
    if ($null -eq $v) {return 'n/a'}
    return [Net.WebUtility]::HtmlEncode([string]$v).Replace('|','&#124;').Replace("`n",' ').Replace("`r",' ')
}
function Write-InventoryReport {
    $r=$summary.reconciliation
    $lines=[System.Collections.Generic.List[string]]::new()
    $lines.Add($(if ($production) {'# RAC Global Online Inventory'} else {'# RAC Global Online Inventory (preview)'})); $lines.Add('')
    $lines.Add("Observation window (UTC): $($summary.started_utc) to $($summary.finished_utc)")
    $lines.Add("Completed: $($summary.complete); assessment: $($summary.assessment); logical API calls: $($summary.request_count)")
    if ($summary.error) {$lines.Add("Error: $(Escape-Cell $summary.error)")}
    $lines.Add('');$lines.Add('## Reconciliation');$lines.Add('')
    $lines.Add('| Metric | Value |');$lines.Add('|---|---:|')
    foreach ($v in @(@('Global online facet before',$summary.global_online_before),@('Global online facet after',$summary.global_online_after),@('Unique observed online records',$r.unique_records),@('Unique online objects',$r.unique_objects),@('Unique online collections',$r.unique_collections),@('Facet minus inventory (before)',$r.facet_minus_inventory_before),@('Facet minus inventory (after)',$r.facet_minus_inventory_after),@('URIs in multiple scopes',$r.multi_scope_uris),@('Conflicting observed titles',$r.title_conflicts),@('Count match',$r.count_match))) {$lines.Add("| $($v[0]) | $(Escape-Cell $v[1]) |")}
    $lines.Add('');$lines.Add('A count match is evidence of numeric reconciliation, not independent proof of completeness or an atomic snapshot. A positive residual is not an identified set of missing objects. Online records are not PDF counts.')
    $lines.Add('');$lines.Add('## Grouped search');$lines.Add('')
    $lines.Add("Pages: $($summary.search_pages.Count); stop reason: $(Escape-Cell $summary.search_stop_reason); duplicate group rows: $($summary.duplicate_group_rows)")
    $lines.Add("Candidate groups: $($summary.candidate_groups); inventoried: $($summary.inventoried_groups); unsupported group URIs: $($summary.unsupported_groups.Count)")
    $lines.Add('| Page | Reported group count | Returned rows | New groups | Next link |');$lines.Add('|---:|---:|---:|---:|---|')
    foreach ($p in $summary.search_pages) {$lines.Add("| $($p.page) | $($p.reported_count) | $($p.rows) | $($p.new_groups) | $($p.has_next) |")}
    $lines.Add('');$lines.Add('## Inventoried scopes');$lines.Add('')
    $lines.Add('| Collection or object | Descendants (all) | Online objects (desc.) | Online collections (desc.) | Self online |');$lines.Add('|---|---:|---:|---:|---|')
    foreach ($s in @($summary.scopes | Sort-Object -Property @{Expression={$_.online_descendants};Descending=$true},title)) {$lines.Add("| [$(Escape-Cell $s.title)](https://dimes.rockarch.org$($s.uri)) | $($s.total_descendants) | $($s.online_objects) | $($s.online_collections) | $($s.self_online) |")}
    $lines.Add('');$lines.Add('Scope totals may overlap. Only the URI union is deduplicated. Root records are tested separately. The descendant denominator includes collections.')
    if ($null -ne $summary.rf_breakdown) {
        $b=$summary.rf_breakdown;$lines.Add('');$lines.Add('## RF direct-child breakdown');$lines.Add("Child scopes: $($b.children_count); missing / extra / overlapping: $($b.missing.Count) / $($b.extra.Count) / $($b.overlap.Count); matched: $($b.matched)")
        $lines.Add('');$lines.Add('| RF child | Descendants (all) | Online objects (desc.) | Online collections (desc.) | Self online |');$lines.Add('|---|---:|---:|---:|---|')
        foreach ($s in @($b.children | Sort-Object -Property @{Expression={$_.online_descendants};Descending=$true},title)) {$lines.Add("| [$(Escape-Cell $s.title)](https://dimes.rockarch.org$($s.uri)) | $($s.total_descendants) | $($s.online_objects) | $($s.online_collections) | $($s.self_online) |")}
    }
    $lines.Add('');$lines.Add('Raw JSON and request SHA-256 log are included. No PDFs or page images downloaded.'); if (-not $production) {$lines.Add('No repository write-back.')} else {$lines.Add('Reused response provenance is listed in summary.json; parent-stage requests are in the parent request log.')}
    $report=Join-Path $work 'report.md';$lines | Set-Content -LiteralPath $report -Encoding utf8
    if (-not $production -and $env:GITHUB_STEP_SUMMARY) {Get-Content -LiteralPath $report -Raw | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY -Encoding utf8}
}
try {
    $f=Read-Measurement 'facets-before' '/facets'
    $summary.global_online_before=Assert-Count $f.online.doc_count 'online.doc_count before'
    $path='/search?online=true&limit=50'
    for ($page=1;$page -le $maxPages;$page++) {
        $s=Read-Measurement "search-online-page$page" $path
        $count=Assert-Count $s.count 'search group count'
        if ($s.results -isnot [array] -or $s.results.Count -gt 50) {throw 'Unexpected grouped search shape'}
        $new=0
        foreach ($g in $s.results) {
            if ($g.uri -isnot [string] -or $g.title -isnot [string]) {throw 'Invalid grouped search row'}
            if ($groups.ContainsKey($g.uri)) {$summary.duplicate_group_rows++;continue}
            if ($groups.Count -ge $maxGroups) {throw 'Group budget exceeded'}
            $groups.Add($g.uri,$g);$new++
        }
        $hasNext=-not [string]::IsNullOrWhiteSpace([string]$s.next)
        $summary.search_pages += [ordered]@{page=$page;reported_count=$count;rows=$s.results.Count;new_groups=$new;has_next=$hasNext}
        if (-not $hasNext) {$summary.search_stop_reason='no_next';break}
        if ($s.results.Count -eq 0) {$summary.search_stop_reason='empty_page_with_next';break}
        if ($new -eq 0) {$summary.search_stop_reason='no_new_groups_with_next';break}
        if ($page -eq $maxPages) {$summary.search_stop_reason='page_budget';break}
        $path=Get-NextSearchPath $s.next ($page*50)
    }
    $summary.candidate_groups=$groups.Count
    foreach ($uri in (Get-SortedStrings $groups.Keys)) {
        if ($uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]+$') {$summary.unsupported_groups+= $uri;continue}
        $id=$uri.Split('/')[-1];$type=$uri.Split('/')[1]
        $name="group-$type-$id-detail"
        $detail=Read-Measurement $name $uri
        Assert-Record $detail $uri
        if ($detail.uri -cne $uri) {throw "Detail URI mismatch: $uri"}
        if ($detail.online) {Add-Observation $records $detail $uri "$name.json"}
        if ($type -ceq 'collections') {
            $name="group-$type-$id-online"
            $d=Read-Measurement $name "$uri/minimap?online=true"
            $m=Test-OnlineMap $d $uri
            foreach ($h in $d.hits) {
                Add-Observation $records $h $uri "$name.json"
                if ($uri -ceq $rf) {$null=$rfSet.Add($h.uri)}
            }
        } else {$m=@{total=0;online=0;objects=0;collections=0}}
        $summary.scopes += [ordered]@{uri=$uri;title=$detail.title;self_online=$detail.online;total_descendants=$m.total;online_descendants=$m.online;online_objects=$m.objects;online_collections=$m.collections}
        $summary.inventoried_groups++
    }
    if ($IncludeRfBreakdown) {
        if (-not $groups.ContainsKey($rf)) {throw 'RF not found in grouped search; cannot reconcile breakdown'}
        $children=Read-Measurement 'rf-children' "$rf/children?limit=100"
        $n=Assert-Count $children.count 'RF children count'
        if ($children.results -isnot [array] -or $children.results.Count -ne $n -or $n -gt 100 -or -not [string]::IsNullOrWhiteSpace([string]$children.next)) {throw 'RF children not fully returned within single-page budget'}
        $seen=New-Set;$membership=New-Map;$childScopes=[System.Collections.Generic.List[object]]::new()
        foreach ($c in $children.results) {
            Assert-Record $c 'RF child'
            if ($c.uri -ceq $rf -or -not $seen.Add($c.uri)) {throw 'Invalid or duplicate RF child'}
            $childHits=[System.Collections.Generic.List[string]]::new()
            if ($c.online) {$childHits.Add($c.uri)}
            if ($c.uri.StartsWith('/collections/',[StringComparison]::Ordinal)) {
                $name='rf-child-'+$c.uri.Split('/')[-1]
                $fullName="minimap_$($c.uri.Split('/')[-1]).json"
                $fullPath=if ($production) {Join-Path $MonitorStage $fullName} else {$null}
                if ($production -and (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
                    $all=Get-RacJson $fullPath
                    $null=Measure-RacCollection $all ($c.uri.Split('/')[-1]) $c.title
                    $online=@($all.hits | Where-Object {$_.online})
                    # No fabricated raw response: derive the filtered set in memory only.
                    $d=@{total=$all.total;total_hits=$online.Count;hits=$online}
                    $summary.reused_responses += [ordered]@{file=$null;source="../$fullName";url="$api$($c.uri)/minimap";sha256=(Get-FileHash -LiteralPath $fullPath -Algorithm SHA256).Hash.ToLowerInvariant();mode='derive_online_from_full_minimap';scope=$c.uri}
                } else {$d=Read-Measurement $name "$($c.uri)/minimap?online=true"}
                $cm=Test-OnlineMap $d $c.uri
                foreach ($h in $d.hits) {$childHits.Add($h.uri)}
            } else {$cm=@{total=0;online=0;objects=0;collections=0}}
            $childScopes.Add([ordered]@{uri=$c.uri;title=$c.title;self_online=$c.online;total_descendants=$cm.total;online_descendants=$cm.online;online_objects=$cm.objects;online_collections=$cm.collections})
            foreach ($u in $childHits) {
                if (-not $membership.ContainsKey($u)) {$membership.Add($u,(New-Set))}
                $null=$membership[$u].Add($c.uri)
            }
        }
        $missing=@($rfSet | Where-Object {-not $membership.ContainsKey($_)})
        $extra=@($membership.Keys | Where-Object {-not $rfSet.Contains($_)})
        $overlap=@($membership.Keys | Where-Object {$membership[$_].Count -gt 1})
        $matched=($missing.Count -eq 0 -and $extra.Count -eq 0 -and $overlap.Count -eq 0)
        $rfScope=@($summary.scopes | Where-Object {$_.uri -ceq $rf})[0]
        $childTotal=[long]$n
        foreach ($cs in $childScopes) {$childTotal += $cs.total_descendants}
        $totalsMatch=($childTotal -eq $rfScope.total_descendants)
        $matched=($matched -and $totalsMatch)
        $summary.rf_breakdown=[ordered]@{children_count=$n;children=$childScopes.ToArray();missing=$missing;extra=$extra;overlap=$overlap;matched=$matched;child_totals_including_self=$childTotal;parent_total=$rfScope.total_descendants;descendant_totals_match=$totalsMatch}
        # Do not silently add observations to the global union from an optional later sub-measurement.
        if ($matched) {foreach ($u in $membership.Keys) {foreach ($c in $membership[$u]) {$null=$records[$u].rf_subcollections.Add($c)}}}
        else {Write-Warning 'RF child union differs; no RF subgroup assignments added to index.'}
    }
    $f=Read-Measurement 'facets-after' '/facets'
    $summary.global_online_after=Assert-Count $f.online.doc_count 'online.doc_count after'
    $summary.complete=$true
} catch {
    $summary.error=$_.Exception.Message
    throw
} finally {
    $summary.finished_utc=[DateTimeOffset]::UtcNow.ToString('o')
    $summary.reconciliation=Get-Reconciliation $records $summary.global_online_before $summary.global_online_after
    if ($summary.complete) {
        if ($summary.reconciliation.count_match -and $summary.unsupported_groups.Count -eq 0 -and $summary.search_stop_reason -in @('no_next','empty_page_with_next') -and $summary.reconciliation.title_conflicts -eq 0 -and (-not $IncludeRfBreakdown -or $summary.rf_breakdown.matched)) {$summary.assessment='numerically_reconciled'}
        else {$summary.assessment='completed_with_uncertainty'}
    }
    $rows=@(Get-IndexRows $records)
    Write-RacJson ([ordered]@{schema_version=1;kind='observed-online-inventory';started_utc=$summary.started_utc;finished_utc=$summary.finished_utc;complete=$summary.complete;assessment=$summary.assessment;reconciliation=$summary.reconciliation;scopes=$summary.scopes;rf_breakdown=$summary.rf_breakdown;records=$rows}) (Join-Path $work 'online-inventory.json')
    Write-RacJson $summary (Join-Path $work 'summary.json')
    Write-InventoryReport
    Write-Host "Inventory results: $work"
}
