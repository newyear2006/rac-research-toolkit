# Dot-source after RacApi.psm1. Production global inventory comparison and reporting.
function Get-RacGlobalMap($Inventory) {
    if ($Inventory.schema_version -ne 1 -or $Inventory.kind -cne 'observed-online-inventory' -or
        $Inventory.complete -ne $true -or $Inventory.assessment -cne 'numerically_reconciled' -or
        $Inventory.reconciliation.count_match -ne $true -or $null -eq $Inventory.rf_breakdown -or
        $Inventory.rf_breakdown.matched -ne $true -or $Inventory.records -isnot [array]) {
        throw 'Global inventory not reconciled; do not publish or compare.'
    }
    $map=[System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    $objects=0; $collections=0
    foreach ($r in $Inventory.records) {
        if ($r.uri -isnot [string] -or $r.uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]+$' -or
            $r.online -isnot [bool] -or -not $r.online -or $r.title -isnot [string] -or
            $r.type -cne $r.uri.Split('/')[1] -or $r.id -cne $r.uri.Split('/')[-1] -or
            $r.collection_uris -isnot [array] -or $r.collection_uris.Count -eq 0 -or
            $r.rf_subcollection_uris -isnot [array] -or $map.ContainsKey($r.uri)) {throw 'Invalid global inventory record'}
        $map.Add($r.uri,$r)
        if ($r.type -ceq 'objects') {$objects++} else {$collections++}
    }
    $rec=$Inventory.reconciliation
    if ($map.Count -ne $rec.unique_records -or $objects -ne $rec.unique_objects -or
        $collections -ne $rec.unique_collections -or $rec.facet_minus_inventory_before -ne 0 -or
        $rec.facet_minus_inventory_after -ne 0 -or $rec.facet_stable -ne $true -or $rec.title_conflicts -ne 0) {
        throw 'Global inventory reconciliation mismatch'
    }
    return ,$map
}
function Test-RacSameUriSet($A,$B) {
    $set=[System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($u in $A) {$null=$set.Add($u)}
    return $set.SetEquals([string[]]@($B))
}
function Compare-RacGlobalMaps($Old,$New) {
    [string[]]$uris=@($New.Keys)
    [Array]::Sort($uris,[StringComparer]::Ordinal)
    foreach ($u in $uris) {
        $b=$New[$u]
        if (-not $Old.ContainsKey($u)) {
            [ordered]@{event='ENTERED_GLOBAL_ONLINE_SET';uri=$u;old=$null;new=$b};continue
        }
        $a=$Old[$u]
        if ($a.title -cne $b.title) {[ordered]@{event='GLOBAL_TITLE_CHANGED';uri=$u;old=$a;new=$b}}
        if (-not (Test-RacSameUriSet $a.collection_uris $b.collection_uris)) {[ordered]@{event='GLOBAL_SCOPE_MEMBERSHIP_CHANGED';uri=$u;old=$a;new=$b}}
        if (-not (Test-RacSameUriSet $a.rf_subcollection_uris $b.rf_subcollection_uris)) {[ordered]@{event='RF_SUBCOLLECTION_CHANGED';uri=$u;old=$a;new=$b}}
    }
    [string[]]$uris=@($Old.Keys)
    [Array]::Sort($uris,[StringComparer]::Ordinal)
    foreach ($u in $uris) {
        if (-not $New.ContainsKey($u)) {[ordered]@{event='LEFT_GLOBAL_ONLINE_SET';uri=$u;old=$Old[$u];new=$null}}
    }
}
function New-RacCompactIndex($Inventory,[string]$RunId,[string]$Path) {
    # Full inventory retains provenance; compact file supports future browser use.
    $scopes=@(foreach ($s in $Inventory.scopes) {[ordered]@{uri=$s.uri;title=$s.title}})
    $children=@(foreach ($s in $Inventory.rf_breakdown.children) {[ordered]@{uri=$s.uri;title=$s.title}})
    $rows=@(foreach ($r in $Inventory.records) {
        [ordered]@{uri=$r.uri;title=$r.title;collection_uris=$r.collection_uris;rf_subcollection_uris=$r.rf_subcollection_uris}
    })
    $value=[ordered]@{schema_version=1;run_id=$RunId;assessment=$Inventory.assessment;online_only=$true;record_count=$rows.Count;scopes=$scopes;rf_children=$children;records=$rows}
    ConvertTo-Json -InputObject $value -Depth 20 -Compress | Set-Content -LiteralPath $Path -Encoding utf8
}
function Get-RacGlobalObservation([string]$Stage,[string]$DataDir,[string]$RunId,$Previous) {
    & (Join-Path $PSScriptRoot 'Measure-GlobalOnlineInventory.ps1') -MonitorStage $Stage
    $folder=Join-Path $Stage 'global'
    $g=Get-RacJson (Join-Path $folder 'summary.json')
    if ($g.assessment -cne 'numerically_reconciled' -or -not $g.complete) {
        throw "Global inventory not reconciled ($($g.assessment)); see global/report.md. No production publication."
    }
    $current=Get-RacJson (Join-Path $folder 'online-inventory.json')
    $new=Get-RacGlobalMap $current
    # Earlier monitored online sets must not contradict the later global union.
    foreach ($f in @(Get-ChildItem -LiteralPath $Stage -File | Where-Object {$_.Name -cmatch '^(minimap_|online_minimap_|online_control_)[A-Za-z0-9]+\.json$'})) {
        $raw=Get-RacJson $f.FullName
        foreach ($h in $raw.hits) {
            if ($h.online -and -not $new.ContainsKey($h.uri)) {throw "Monitored online URI missing from global inventory: $($h.uri)"}
        }
    }
    $events=@();$compared=$false;$priorId=$null
    if ($null -ne $Previous -and $Previous.source -eq 'automated_api' -and $Previous.Contains('global_inventory')) {
        if ($Previous.global_inventory.assessment -cne 'numerically_reconciled') {throw 'Previous global summary not reconciled'}
        $priorId=$Previous.run_id
        if ($priorId -cnotmatch '^\d{4}-\d{2}-\d{2}_\d{9}_UTC$') {throw 'Invalid prior run ID'}
        $prior=Get-RacJson (Join-Path $DataDir "snapshots/$priorId/global/online-inventory.json")
        $old=Get-RacGlobalMap $prior
        $events=@(Compare-RacGlobalMaps $old $new)
        $compared=$true
    }
    $kinds=@('ENTERED_GLOBAL_ONLINE_SET','LEFT_GLOBAL_ONLINE_SET','GLOBAL_TITLE_CHANGED','GLOBAL_SCOPE_MEMBERSHIP_CHANGED','RF_SUBCOLLECTION_CHANGED')
    $counts=[ordered]@{}
    foreach ($k in $kinds) {$counts[$k]=@($events | Where-Object {$_.event -ceq $k}).Count}
    Write-RacJson $events (Join-Path $folder 'global_changes.json')
    New-RacCompactIndex $current $RunId (Join-Path $folder 'online-index.min.json')
    return [ordered]@{assessment=$g.assessment;reconciliation=$g.reconciliation;global_online_before=$g.global_online_before;global_online_after=$g.global_online_after;candidate_groups=$g.candidate_groups;inventoried_groups=$g.inventoried_groups;search_stop_reason=$g.search_stop_reason;scopes=$g.scopes;rf_breakdown=$g.rf_breakdown;request_count=$g.request_count;reused_response_count=$g.reused_responses.Count;compared=$compared;previous_global_run_id=$priorId;event_counts=$counts;index_path="snapshots/$RunId/global/online-inventory.json";compact_index_path="snapshots/$RunId/global/online-index.min.json"}
}
function Add-RacGlobalReport($Current,$Previous,[string]$Path) {
    function GCell($x) { [Net.WebUtility]::HtmlEncode([string]$x).Replace('|','&#124;').Replace('[','&#91;').Replace(']','&#93;').Replace("`n",' ').Replace("`r",' ').Replace('*','&#42;').Replace('_','&#95;').Replace('`','&#96;') }
    function GNum($v) {if ($null -eq $v) {'n/a'} else {([long]$v).ToString('N0',[Globalization.CultureInfo]::InvariantCulture)}}
    function GDelta($a,$b) {if ($null -eq $b) {'n/a'} else { $v=[long]$a-[long]$b; if ($v -gt 0) {'+'+(GNum $v)} else {GNum $v}}}
    function GDate($row) {if ($null -eq $row) {'n/a'} elseif ($row.status -eq 'potentially_capped') {'≥ '+(GNum $row.count)+' (potentially capped)'} else {GNum $row.count}}
    $lines=[System.Collections.Generic.List[string]]::new();$lines.Add('');$lines.Add('## Historical start-year measurements');$lines.Add('')
    $lines.Add('| Start-year filter | Current | Previous | Change |');$lines.Add('|---|---:|---:|---:|')
    foreach ($d in $Current.extended.dates) {
        $old=$null;$delta='n/a'
        if ($null -ne $Previous -and $Previous.Contains('extended') -and $Previous.extended.Contains('dates')) {$old=$Previous.extended.dates | Where-Object {$_.name -ceq $d.name} | Select-Object -First 1}
        if ($null -ne $old -and $old.status -eq 'reported_below_threshold' -and $d.status -eq 'reported_below_threshold') {$delta=GDelta $d.count $old.count}
        $lines.Add("| $(GCell $d.name) | $(GDate $d) | $(GDate $old) | $delta |")
    }
    $lines.Add('');$lines.Add('Online object-list queries using indexed start-year filters. These are not document creation dates, may contain overlapping assignments or omit undated records, and are not summed. Counts at or above 10,000 may be capped.');$lines.Add('')
    $g=$Current.global_inventory;$r=$g.reconciliation;$prior=$null
    if ($null -ne $Previous -and $Previous.Contains('global_inventory')) {$prior=$Previous.global_inventory}
    $base='../../data/snapshots/'+$Current.run_id+'/global/'
    $lines.Add('## Global online inventory');$lines.Add('')
    $lines.Add('Assessment: `'+$g.assessment+'`. Numeric agreement is strong evidence, not independent proof of completeness or a simultaneous snapshot.');$lines.Add('')
    $lines.Add('| Metric | Current | Previous | Change |');$lines.Add('|---|---:|---:|---:|')
    foreach ($pair in @(@('Unique online records','unique_records'),@('Unique online objects','unique_objects'),@('Unique online collections','unique_collections'),@('Records in multiple scopes','multi_scope_uris'))) {
        $a=$r[$pair[1]];$b=if ($null -ne $prior) {$prior.reconciliation[$pair[1]]} else {$null}
        $lines.Add("| $($pair[0]) | $(GNum $a) | $(GNum $b) | $(GDelta $a $b) |")
    }
    $lines.Add('');$lines.Add("Facet count before/after: $(GNum $g.global_online_before) / $(GNum $g.global_online_after). Difference: $(GNum $r.facet_minus_inventory_after). Groups inventoried: $($g.inventoried_groups) / $($g.candidate_groups). Search stop: $($g.search_stop_reason).")
    $lines.Add('');$lines.Add("Global-specific logical requests: $($g.request_count); same-run responses reused: $($g.reused_response_count).")
    $lines.Add('');$lines.Add('[Full online inventory]('+$base+'online-inventory.json) · [Compact index]('+$base+'online-index.min.json) · [Audit report]('+$base+'report.md) · [Raw provenance]('+$base+'summary.json)');$lines.Add('')
    $lines.Add('### Online collection scopes');$lines.Add('')
    $lines.Add('| Scope | All descendants | Online object descendants | Online collection descendants | Root online | Online in scope incl. root | Change (online) |');$lines.Add('|---|---:|---:|---:|---|---:|---:|')
    foreach ($s in @($g.scopes | Sort-Object -Property @{Expression={$_.online_descendants};Descending=$true},title)) {
        $old=$null;if ($null -ne $prior) {$old=$prior.scopes | Where-Object {$_.uri -ceq $s.uri} | Select-Object -First 1}
        $n=[long]$s.online_descendants+[int]$s.self_online
        $p=if ($null -ne $old) {[long]$old.online_descendants+[int]$old.self_online} else {$null}
        $lines.Add("| [$(GCell $s.title)](https://dimes.rockarch.org$($s.uri)) | $(GNum $s.total_descendants) | $(GNum $s.online_objects) | $(GNum $s.online_collections) | $($s.self_online) | $(GNum $n) | $(GDelta $n $p) |")
    }
    $lines.Add('');$lines.Add('Scopes may overlap; only the global URI union is deduplicated. A root is not part of its descendant denominator. Missing scopes are not interpreted as deleted.');$lines.Add('')
    $b=$g.rf_breakdown
    $lines.Add('### Rockefeller Foundation direct-child breakdown');$lines.Add('')
    $lines.Add("Child scopes: $($b.children_count); online membership reconciliation: $($b.matched); descendant totals including the children themselves: $(GNum $b.child_totals_including_self) / $(GNum $b.parent_total).")
    $lines.Add('');$lines.Add('| Child scope | All descendants | Online objects (desc.) | Online collections (desc.) | Root online | Change (online incl. root) |');$lines.Add('|---|---:|---:|---:|---|---:|')
    foreach ($s in @($b.children | Sort-Object -Property @{Expression={$_.online_descendants};Descending=$true},title)) {
        $old=$null;if ($null -ne $prior) {$old=$prior.rf_breakdown.children | Where-Object {$_.uri -ceq $s.uri} | Select-Object -First 1}
        $n=[long]$s.online_descendants+[int]$s.self_online
        $p=if ($null -ne $old) {[long]$old.online_descendants+[int]$old.self_online} else {$null}
        $lines.Add("| [$(GCell $s.title)](https://dimes.rockarch.org$($s.uri)) | $(GNum $s.total_descendants) | $(GNum $s.online_objects) | $(GNum $s.online_collections) | $($s.self_online) | $(GDelta $n $p) |")
    }
    $lines.Add('');$lines.Add('### Global inventory changes');$lines.Add('')
    if ($g.compared) {
        $lines.Add('Comparison with `'+$g.previous_global_run_id+'`.');$lines.Add('');$lines.Add('| Event | Count |');$lines.Add('|---|---:|')
        foreach ($k in $g.event_counts.Keys) {$lines.Add("| $k | $(GNum $g.event_counts[$k]) |")}
    } else {$lines.Add('First production global inventory; no previous comparable global observation. Preview runs are not silently imported. Zero event counts are not evidence of no change.')}
    $lines.Add('');$lines.Add('[Full global event list]('+$base+'global_changes.json). Entry or absence is an observation of index membership, not proof of digitization or deletion. Changes in record order, source filenames and technical index position are not events.');$lines.Add('')
    $lines | Add-Content -LiteralPath $Path -Encoding utf8
}
