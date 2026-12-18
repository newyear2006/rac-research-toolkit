# Dot-source after importing RacApi.psm1. Production extended statistics.
function Assert-Count($Value,[string]$Name) {
    if (($Value -isnot [int] -and $Value -isnot [long]) -or $Value -lt 0) { throw "Invalid count: $Name" }
    [long]$Value
}
function Measure-ListCount($Data,[string]$Name,[string]$Path) {
    $data = $Data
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
        if ($h.title -isnot [string]) { throw "Invalid title: $Id" }
        if ($h.online -isnot [bool] -or -not $h.online) { throw "Online filter returned non-online record: $Id" }
        if ($h.uri.StartsWith('/objects/',[StringComparison]::Ordinal)) { $objects++ } else { $collections++ }
    }
    [ordered]@{id=$Id; name=$Name; total_descendants=$total; online_descendants=$hits; online_objects=$objects; online_collections=$collections; descendant_online_percent=$(if ($total -gt 0) {100.0*$hits/$total} else {$null}); consistency_passed=$true}
}

function Test-RacOnlineControl($All,$Filtered,[string]$Id,[string]$Name) {
    $expected=Measure-RacCollection $All $Id $Name
    $observed=Measure-FilteredMinimap $Filtered $Id $Name
    $set=[System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($h in $All.hits) { if ($h.online) { $null=$set.Add($h.uri) } }
    if (-not $set.SetEquals([string[]]@($Filtered.hits | ForEach-Object { $_.uri })) -or
        $expected.total -ne $observed.total_descendants -or
        $expected.online_objects -ne $observed.online_objects -or
        $expected.online_collections -ne $observed.online_collections) {
        throw 'RG12 online-filter control failed; catalogue may have changed between requests.'
    }
    return $true
}

function Compare-RacOnlineScope($Previous,$Current,[string]$Id) {
    # Filtered sets alone cannot distinguish new records, status flips and scope moves.
    $old=[System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    $new=[System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    foreach ($h in $Previous.hits) { $old.Add($h.uri,$h) }
    foreach ($h in $Current.hits) { $new.Add($h.uri,$h) }
    foreach ($uri in $new.Keys) {
        if (-not $old.ContainsKey($uri)) {
            [ordered]@{collection_id=$Id;uri=$uri;event='ENTERED_ONLINE_SET';old=$null;new=$new[$uri]}
        } elseif ($old[$uri].title -cne $new[$uri].title) {
            [ordered]@{collection_id=$Id;uri=$uri;event='ONLINE_TITLE_CHANGED';old=$old[$uri];new=$new[$uri]}
        }
    }
    foreach ($uri in $old.Keys) {
        if (-not $new.ContainsKey($uri)) {
            [ordered]@{collection_id=$Id;uri=$uri;event='LEFT_ONLINE_SET';old=$old[$uri];new=$null}
        }
    }
}

function Get-RacExtendedObservation($Config,[string]$Stage,[string]$Log,[string]$DataDir,$Previous) {
    $api='https://api.rockarch.org'
    $controlId='iqYdKDR7vDiPyXDWrD9R9C'
    $all=Get-RacJson (Join-Path $Stage "minimap_$controlId.json")
    $filtered=Invoke-RacJson -Url "$api/collections/$controlId/minimap?online=true" -Destination (Join-Path $Stage "online_control_$controlId.json") -Log $Log -Config $Config
    $null=Test-RacOnlineControl $all $filtered $controlId 'RG 12'
    $queries=[ordered]@{'objects-all'='/objects?limit=1';'objects-online'='/objects?online=true&limit=1'}
    foreach ($genre in @('documents','photographs','moving image','audio')) {
        $queries.Add('online-'+$genre.Replace(' ','-'),('/objects?online=true&genre='+[uri]::EscapeDataString($genre)+'&limit=1'))
    }
    $counts=@(foreach ($q in $queries.GetEnumerator()) {
        $raw=Invoke-RacJson -Url ($api+$q.Value) -Destination (Join-Path $Stage "list_$($q.Key).json") -Log $Log -Config $Config
        Measure-ListCount $raw $q.Key $q.Value
    })
    $dateQueries=[ordered]@{'start-before-1900'='/objects?online=true&start_date__lt=1900&limit=1'}
    for ($year=1900; $year -lt 2000; $year+=10) {
        $end=$year+10
        $dateQueries.Add("start-$year-$($end-1)","/objects?online=true&start_date__gte=$year&start_date__lt=$end&limit=1")
    }
    $dateQueries.Add('start-2000-or-later','/objects?online=true&start_date__gte=2000&limit=1')
    $dates=@(foreach ($q in $dateQueries.GetEnumerator()) {
        $raw=Invoke-RacJson -Url ($api+$q.Value) -Destination (Join-Path $Stage "list_$($q.Key).json") -Log $Log -Config $Config
        Measure-ListCount $raw $q.Key $q.Value
    })
    $scopes=[System.Collections.Generic.List[object]]::new()
    $events=[System.Collections.Generic.List[object]]::new()
    $compared=[System.Collections.Generic.List[string]]::new()
    foreach ($s in $Config.online_scopes) {
        Write-Host "Measuring online scope $($s.name) ($($s.id))"
        $file="online_minimap_$($s.id).json"
        $raw=Invoke-RacJson -Url "$api/collections/$($s.id)/minimap?online=true" -Destination (Join-Path $Stage $file) -Log $Log -Config $Config
        $m=Measure-FilteredMinimap $raw $s.id $s.name
        $m['observed_utc']=[DateTimeOffset]::UtcNow.ToString('o')
        $scopes.Add($m)
        if ($null -ne $Previous -and $Previous.source -eq 'automated_api' -and $Previous.Contains('extended') -and @($Previous.extended.scopes | Where-Object { $_.id -ceq $s.id }).Count -eq 1) {
            $old=Get-RacJson (Join-Path $DataDir "snapshots/$($Previous.run_id)/$file")
            $null=Measure-FilteredMinimap $old $s.id $s.name
            foreach ($e in @(Compare-RacOnlineScope $old $raw $s.id)) { $events.Add($e) }
            $compared.Add($s.id)
        }
    }
    Write-RacJson ($events.ToArray()) (Join-Path $Stage 'online_scope_changes.json')
    return [ordered]@{control_passed=$true;counts=$counts;dates=$dates;scopes=$scopes.ToArray();compared_scope_ids=$compared.ToArray();event_counts=[ordered]@{
        ENTERED_ONLINE_SET=@($events | Where-Object {$_.event -ceq 'ENTERED_ONLINE_SET'}).Count
        LEFT_ONLINE_SET=@($events | Where-Object {$_.event -ceq 'LEFT_ONLINE_SET'}).Count
        ONLINE_TITLE_CHANGED=@($events | Where-Object {$_.event -ceq 'ONLINE_TITLE_CHANGED'}).Count
    }}
}
