# Dot-source this file to load the report renderer.
function New-RacReport {
    param($Current, $Previous, $Events, [string]$Path)
    $culture = [Globalization.CultureInfo]::InvariantCulture
    function Fmt($n, [string]$pattern='N0') {
        if ($null -eq $n) { return 'n/a' }
        return ([double]$n).ToString($pattern,$culture)
    }
    function Delta($n,$old,[string]$pattern='N0') {
        if ($null -eq $n -or $null -eq $old) { return 'n/a' }
        $d=$n-$old; $prefix=if ($d -gt 0) {'+'} else {''}
        return $prefix+(Fmt $d $pattern)
    }
    function Rel($n,$old) {
        if ($null -eq $old -or $old -eq 0) { return 'n/a' }
        return (Delta (100.0*$n/$old) 100 'N2')+'%'
    }
    function Cell([string]$s) {
        return [System.Net.WebUtility]::HtmlEncode($s).Replace('|','&#124;').Replace("`r",' ').Replace("`n",' ').Replace('`','&#96;').Replace('[','&#91;').Replace(']','&#93;').Replace('*','&#42;').Replace('_','&#95;')
    }
    $lines=[System.Collections.Generic.List[string]]::new()
    $lines.Add('# RAC Archive Monitor - '+$Current.started_utc)
    $lines.Add('')
    $lines.Add('Independent research project; not an official RAC report.')
    $lines.Add('')
    $lines.Add('- Observation window (UTC): '+$Current.started_utc+' to '+$Current.finished_utc)
    $lines.Add('- Run ID: `'+$Current.run_id+'`')
    $lines.Add('- Code version: `'+$Current.toolkit_version+'`; source commit: `'+$Current.code_commit+'`')
    $lines.Add('- [Raw responses, request log, summary and changes](../../data/snapshots/'+$Current.run_id+'/)')
    $lines.Add('- [Measurement methodology](../../docs/methodology.md)')
    if ($null -ne $Previous) {
        $lines.Add('- Comparison: '+$Previous.started_utc+' (`'+$Previous.run_id+'`; '+$Previous.source+')')
    } else { $lines.Add('- Comparison: no previous observation available.') }
    $lines.Add('')
    $lines.Add('## Global catalogue indicators')
    $lines.Add('')
    $lines.Add('| Indicator | Current | Previous | Absolute change | Relative change |')
    $lines.Add('|---|---:|---:|---:|---:|')
    $pOnline=$null; $pFormats=$null
    if ($null -ne $Previous) { $pOnline=$Previous.facets.online_records; $pFormats=$Previous.facets.format }
    $n=$Current.facets.online_records
    $lines.Add("| Records marked online | $(Fmt $n) | $(Fmt $pOnline) | $(Delta $n $pOnline) | $(Rel $n $pOnline) |")
    foreach ($key in @($Current.facets.format.Keys | Sort-Object -CaseSensitive)) {
        $n=$Current.facets.format[$key]; $p=$null
        if ($null -ne $pFormats -and @($pFormats.Keys) -ccontains $key) { $p=$pFormats[$key] }
        $lines.Add("| Format: $(Cell $key) | $(Fmt $n) | $(Fmt $p) | $(Delta $n $p) | $(Rel $n $p) |")
    }
    if ($null -ne $pFormats) {
        foreach ($key in @($pFormats.Keys | Sort-Object -CaseSensitive)) {
            if (@($Current.facets.format.Keys) -cnotcontains $key) { $lines.Add("| Format: $(Cell $key) | not returned | $(Fmt $pFormats[$key]) | n/a | n/a |") }
        }
    }
    $p=$null
    if ($null -ne $pFormats) {
        $missing=@($pFormats.Keys | Where-Object { @($Current.facets.format.Keys) -cnotcontains $_ })
        $added=@($Current.facets.format.Keys | Where-Object { @($pFormats.Keys) -cnotcontains $_ })
        if ($missing.Count -eq 0 -and $added.Count -eq 0) { $p=$Previous.facets.format_assignments }
    }
    $n=$Current.facets.format_assignments
    $lines.Add("| Sum of returned format buckets | $(Fmt $n) | $(Fmt $p) | $(Delta $n $p) | $(Rel $n $p) |")
    $lines.Add('')
    $lines.Add('Format buckets are assignments, not a deduplicated record total. No archive-wide coverage ratio is calculated from them.')
    $lines.Add('')
    $lines.Add('Returned date extrema (unvalidated): min = '+(Fmt $Current.facets.min_date -pattern '0')+'; max = '+(Fmt $Current.facets.max_date -pattern '0')+'.')
    $lines.Add('')
    foreach ($field in @('creator','subject')) {
        if ($Current.facets.Contains($field) -and @($Current.facets[$field]).Count -gt 0) {
            $lines.Add('## '+$field.Substring(0,1).ToUpperInvariant()+$field.Substring(1)+' facet (up to 10 highest returned buckets)')
            $lines.Add('')
            $lines.Add('| Label | Returned count |')
            $lines.Add('|---|---:|')
            foreach ($bucket in @($Current.facets[$field] | Sort-Object -Property { $_.doc_count } -Descending | Select-Object -First 10)) {
                $lines.Add("| $(Cell $bucket.key) | $(Fmt $bucket.doc_count) |")
            }
            $lines.Add('')
            $lines.Add('Counts may overlap and are not restricted to online objects. Full returned buckets are in the raw snapshot.')
            $lines.Add('')
        }
    }
    $lines.Add('## Monitored collections')
    $lines.Add('')
    $lines.Add('| Collection | Descendants | Objects | Collections | Online objects | Offline objects | Online collections | Coverage | Change (online) | Change (pp) |')
    $lines.Add('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    foreach ($c in $Current.collections) {
        $old=$null
        if ($null -ne $Previous) { $old=@($Previous.collections | Where-Object { $_.id -ceq $c.id }) | Select-Object -First 1 }
        $pOnline=$null; $pQuote=$null
        if ($null -ne $old) { $pOnline=$old.online_objects; $pQuote=$old.online_quote_percent }
        $quote=if ($null -eq $c.online_quote_percent) {'n/a'} else {(Fmt $c.online_quote_percent 'N4')+'%'}
        $label='['+(Cell $c.name)+'](https://dimes.rockarch.org/collections/'+$c.id+')'
        $lines.Add("| $label | $(Fmt $c.total) | $(Fmt $c.objects) | $(Fmt $c.collections) | $(Fmt $c.online_objects) | $(Fmt $c.offline_objects) | $(Fmt $c.online_collections) | $quote | $(Delta $c.online_objects $pOnline) | $(Delta $c.online_quote_percent $pQuote 'N4') |")
    }
    $lines.Add('')
    $lines.Add('All included Minimaps passed the returned-count, unique-URI, type and Boolean online-status checks. This is not an independent completeness guarantee.')
    $lines.Add('Coverage = online objects / all objects; collections excluded. Scopes may overlap, so their counts are not added.')
    $lines.Add('')
    if ($Current.Contains('extended')) {
        $ex=$Current.extended
        $priorEx=$null
        if ($null -ne $Previous -and $Previous.Contains('extended')) { $priorEx=$Previous.extended }
        $lines.Add('## Extended archive statistics')
        $lines.Add('')
        $lines.Add('RG12 filtered/unfiltered online URI control: passed.')
        $lines.Add('')
        $lines.Add('| Object-list measurement | Current | Previous | Absolute change |')
        $lines.Add('|---|---:|---:|---:|')
        foreach ($row in $ex.counts) {
            $oldRow=$null
            if ($null -ne $priorEx) { $oldRow=@($priorEx.counts | Where-Object { $_.name -ceq $row.name }) | Select-Object -First 1 }
            $now=Fmt $row.count; $before='n/a'; $change='n/a'
            if ($row.status -eq 'potentially_capped') { $now='≥ '+$now+' (potentially capped)' }
            if ($null -ne $oldRow) {
                $before=Fmt $oldRow.count
                if ($oldRow.status -eq 'potentially_capped') { $before='≥ '+$before+' (potentially capped)' }
                if ($row.status -eq 'reported_below_threshold' -and $oldRow.status -eq 'reported_below_threshold') { $change=Delta $row.count $oldRow.count }
            }
            $lines.Add("| $(Cell $row.name) | $now | $before | $change |")
        }
        $lines.Add('')
        $lines.Add('Object-list values at or above 10,000 may be capped. Values below the threshold are reported API counts, not independently verified totals. Media categories may overlap or omit records; no unique total is inferred.')
        $lines.Add('')
        $lines.Add('### Large collection scopes (online filter)')
        $lines.Add('')
        $lines.Add('| Scope | All descendants | Online descendants | Online objects | Online collections | Online share of descendants | Change (all descendants) | Change (online objects) |')
        $lines.Add('|---|---:|---:|---:|---:|---:|---:|---:|')
        foreach ($s in $ex.scopes) {
            $oldScope=$null; $prevTotal=$null; $prevOnline=$null
            if ($null -ne $priorEx) { $oldScope=@($priorEx.scopes | Where-Object {$_.id -ceq $s.id}) | Select-Object -First 1 }
            if ($null -ne $oldScope) { $prevTotal=$oldScope.total_descendants; $prevOnline=$oldScope.online_objects }
            $share=if ($null -eq $s.descendant_online_percent) {'n/a'} else {(Fmt $s.descendant_online_percent 'N4')+'%'}
            $label='['+(Cell $s.name)+'](https://dimes.rockarch.org/collections/'+$s.id+')'
            $lines.Add("| $label | $(Fmt $s.total_descendants) | $(Fmt $s.online_descendants) | $(Fmt $s.online_objects) | $(Fmt $s.online_collections) | $share | $(Delta $s.total_descendants $prevTotal) | $(Delta $s.online_objects $prevOnline) |")
        }
        $lines.Add('')
        $lines.Add('Denominators include all descendants, not just archival objects. Scopes may overlap. The online filter does not return offline records; its totals and URI sets are checked for internal consistency. No global unique-object coverage ratio is inferred.')
        $lines.Add('')
        $lines.Add('### Changes in filtered online sets')
        $lines.Add('')
        if (@($ex.compared_scope_ids).Count -eq 0) {
            $lines.Add('First production observation for these filtered scopes; no comparable previous online inventory. Preview artifacts are not part of this time series.')
        } else {
            $lines.Add('Compared scopes: '+($ex.compared_scope_ids -join ', ')+'.')
            $lines.Add('')
            $lines.Add('| Event | Count |')
            $lines.Add('|---|---:|')
            foreach ($kind in @('ENTERED_ONLINE_SET','LEFT_ONLINE_SET','ONLINE_TITLE_CHANGED')) { $lines.Add("| $kind | $(Fmt $ex.event_counts[$kind]) |") }
            $lines.Add('')
            $lines.Add('[Full online-set event list](../../data/snapshots/'+$Current.run_id+'/online_scope_changes.json). Membership changes do not distinguish digitization, status change, new records, reclassification or deletion.')
        }
        $lines.Add('')
    }
    $lines.Add('## Observed changes in Minimap records')
    $lines.Add('')
    if (@($Current.compared_collection_ids).Count -eq 0) {
        $lines.Add('No previous complete record-level snapshots for comparison. Aggregate baseline values do not identify individual changed records.')
    } else {
        $lines.Add('Compared scopes: '+(@($Current.compared_collection_ids) -join ', ')+'. Scopes without a prior full Minimap are excluded.')
        $lines.Add('')
        $lines.Add('| Event | Count |')
        $lines.Add('|---|---:|')
        foreach ($kind in @('NEW_IN_SCOPE','MISSING_FROM_SCOPE','BECAME_ONLINE','NO_LONGER_ONLINE','TITLE_CHANGED')) {
            $lines.Add("| $kind | $(@($Events | Where-Object { $_.event -ceq $kind }).Count) |")
        }
        $lines.Add('')
        $lines.Add('Events are observations, not proof of digitization dates or deletion. A single record can generate multiple events and may occur in multiple scopes.')
        if (@($Events).Count -gt 0) {
            $lines.Add('')
            $lines.Add('First 20 events (full list in `changes.json`):')
            $lines.Add('')
            $lines.Add('| Event | Record | Title |')
            $lines.Add('|---|---|---|')
            foreach ($e in @($Events | Select-Object -First 20)) {
                $title=if ($null -ne $e.new) {$e.new.title} else {$e.old.title}
                $lines.Add("| $($e.event) | [$($e.uri)](https://dimes.rockarch.org$($e.uri)) | $(Cell $title) |")
            }
        }
    }
    $lines.Add('')
    $lines.Add('No PDF, manifest or archival content was downloaded by this monitor. Creator and subject facet buckets are preserved in `facets.json`; no claim of completeness is made for those buckets.')
    $lines | Set-Content -LiteralPath $Path -Encoding utf8
}
