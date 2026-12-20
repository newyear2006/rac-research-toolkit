function Search-RacCatalogue {
    <#
    .SYNOPSIS
    Search public archival descriptions (not historical document contents).
    .DESCRIPTION
    Literal AND search by default; -Phrase requests adjacent tokens. Dates overlap inclusive bounds. Unknown dates are excluded when filtering unless -IncludeUnknownDates is set. METS evidence is historical and never asserts current availability.
    .EXAMPLE
    Search-RacCatalogue 'Nelson Rockefeller' -YearFrom 1947 -YearTo 1947
    .EXAMPLE
    Search-RacCatalogue -Date ([datetime]'1963-11-22') -DateMatch Exact -CountOnly
    .EXAMPLE
    Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197
    #>
    [CmdletBinding()]
    param(
        [Parameter(Position=0)][ValidateNotNullOrEmpty()][string]$Query,
        [switch]$Phrase,[ValidateSet('Legacy','Global','Direct')][string]$SearchScope='Legacy',[switch]$AllFields,[Alias('Aid')][ValidateNotNullOrEmpty()][string]$FindingAid,
        [ValidateNotNullOrEmpty()][string]$Level,[ValidateNotNullOrEmpty()][string]$AspaceUri,
        [ValidateRange(1,9999)][int]$YearFrom,[ValidateRange(1,9999)][int]$YearTo,[switch]$IncludeUnknownDates,
        [datetime]$Date,[datetime]$DateFrom,[datetime]$DateTo,
        [ValidateSet('Overlap','Contained','Exact')][string]$DateMatch='Overlap',[switch]$CountOnly,[switch]$Statistics,
        [ValidateNotNullOrEmpty()][string]$Box,[ValidateNotNullOrEmpty()][string]$Folder,
        [ValidateSet('Any','Linked','Unlinked')][string]$Mets='Any',[switch]$IncludeResources,[ValidateRange(1,1000)][int]$Limit=20
    )
    $ErrorActionPreference = 'Stop'
    $where = [System.Collections.Generic.List[string]]::new(); $params = @{}
    $join = ''; $order = 'n.aid,n.id'; $score = 'NULL'
    if ($AllFields) {
        if ($PSBoundParameters.ContainsKey('SearchScope') -and $SearchScope -ne 'Global') { throw 'AllFields conflicts with SearchScope' }
        $SearchScope='Global'
    }
    if ($SearchScope -ne 'Legacy') {
        if (-not $script:RacMeta -or $script:RacMeta.schema -ne '2') { throw 'Global/direct search requires catalogue schema 2' }
        $words=@(Get-RacWords $Query)
        if (-not $words.Count -or $words.Count -gt 32) { throw 'Expected 1-32 search words' }
        $terms=if ($Phrase) { @('"'+($words -join ' ')+'"') } else { @($words | ForEach-Object {'"'+$_+'"'}) }
        $ctes=@();$selects=@();$i=0
        foreach ($term in $terms) {
            $base="SELECT rowid AS node_id FROM catalogue_fts WHERE catalogue_fts MATCH @base$i UNION SELECT rowid FROM catalogue_extra_fts WHERE catalogue_extra_fts MATCH @extra$i"
            $params["base$i"]=if($SearchScope -eq 'Direct'){'{title description terms signature date_text} : '+$term}else{$term}
            $params["extra$i"]=$term
            if ($SearchScope -eq 'Global') {
                $base+=" UNION SELECT d.node_id FROM catalogue_mets_fts f JOIN catalogue_mets_titles t ON t.id=f.rowid JOIN digital_objects d ON d.path=t.path WHERE catalogue_mets_fts MATCH @mets$i AND d.status='exact' AND d.node_id IS NOT NULL"
                $params["mets$i"]=$term
            }
            $ctes+="term$i AS ($base)";$selects+="SELECT node_id FROM term$i";$i++
        }
        $where.Add("n.id IN (WITH $($ctes -join ', ') $($selects -join ' INTERSECT '))")
    } elseif ($Query) {
        # Python [^\W_]+ is Unicode letters/numbers, not punctuation or underscores.
        $words = @(Get-RacWords $Query)
        if (-not $words.Count) { throw 'Search must contain letters or digits' }
        $params.q = if ($Phrase) { '"'+($words -join ' ')+'"' } else { ($words | ForEach-Object { '"'+$_+'"' }) -join ' AND ' }
        $join = 'JOIN catalogue_fts ON catalogue_fts.rowid=n.id'; $where.Add('catalogue_fts MATCH @q'); $score = 'bm25(catalogue_fts,5,1,1,2,2,1)'; $order = 'score,n.aid,n.id'
    }
    if ($FindingAid) { $where.Add('n.aid=@aid'); $params.aid = Convert-RacAid $FindingAid }
    if ($Level) { $where.Add('n.level=@level'); $params.level = $Level }
    if ($AspaceUri) { $where.Add('n.aspace_uri=@uri'); $params.uri = $AspaceUri }
    $dates = [System.Collections.Generic.List[string]]::new()
    if ($PSBoundParameters.ContainsKey('YearFrom')) { $dates.Add('n.year_end>=@yf'); $params.yf=$YearFrom }
    if ($PSBoundParameters.ContainsKey('YearTo')) { $dates.Add('n.year_start<=@yt'); $params.yt=$YearTo }
    if ($dates.Count -eq 2 -and $YearFrom -gt $YearTo) { throw 'Invalid year range' }
    if ($dates.Count) {
        $condition = $dates -join ' AND '
        if ($IncludeUnknownDates) { $condition = "($condition OR n.year_start IS NULL)" }
        $where.Add("($condition)")
    }
    $hasDate=$PSBoundParameters.ContainsKey('Date'); $hasFrom=$PSBoundParameters.ContainsKey('DateFrom'); $hasTo=$PSBoundParameters.ContainsKey('DateTo')
    $historical=$hasDate -or $hasFrom -or $hasTo
    if ($historical) {
        if ($hasDate -and ($hasFrom -or $hasTo)) { throw 'Use Date or DateFrom/DateTo, not both' }
        if ($dates.Count) { throw 'Use date bounds or year bounds, not both' }
        if (-not $script:RacMeta -or $script:RacMeta.schema -ne '2') { throw 'Historical date search requires catalogue schema 2' }
        if ($hasDate) { $DateFrom=$Date; $DateTo=$Date; $hasFrom=$true; $hasTo=$true }
        if ($hasFrom -and $hasTo -and $DateFrom.Date -gt $DateTo.Date) { throw 'Invalid date range' }
        $parts=[Collections.Generic.List[string]]::new(); $parts.Add('d.lower_bound IS NOT NULL')
        if ($DateMatch -eq 'Exact') { $parts.Add("d.lower_bound=d.upper_bound AND d.start_precision='day' AND d.end_precision='day'") }
        if ($hasFrom) { $column=if($DateMatch -eq 'Overlap'){'upper_bound'}else{'lower_bound'}; $parts.Add("d.$column>=@df"); $params.df=$DateFrom.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture) }
        if ($hasTo) { $column=if($DateMatch -eq 'Overlap'){'lower_bound'}else{'upper_bound'}; $parts.Add("d.$column<=@dt"); $params.dt=$DateTo.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture) }
        $condition="n.id IN (SELECT d.node_id FROM archival_date_fields d WHERE $($parts -join ' AND '))"
        if ($IncludeUnknownDates) { $condition+=' OR NOT EXISTS (SELECT 1 FROM archival_date_fields d WHERE d.node_id=n.id AND d.lower_bound IS NOT NULL)' }
        $where.Add("($condition)")
    } elseif ($DateMatch -ne 'Overlap') { throw 'DateMatch requires date bounds' }
    foreach ($typ in @('box','folder')) {
        $val = if ($typ -eq 'box') { $Box } else { $Folder }
        if ($val) { $where.Add("EXISTS (SELECT 1 FROM containers c WHERE c.node_id=n.id AND c.type=@${typ}type AND c.value=@$typ)"); $params[$typ]=$val; $params["${typ}type"]=$typ }
    }
    if ($Mets -ne 'Any') { $prefix = if ($Mets -eq 'Unlinked') {'NOT '} else {''}; $where.Add("${prefix}EXISTS (SELECT 1 FROM digital_objects d WHERE d.node_id=n.id)") }
    if (-not $where.Count) { throw 'At least one search/filter required' }
    if (-not $IncludeResources) { $where.Add("n.kind='component'") }
    if ($Statistics) {
        if ($CountOnly) { throw 'Statistics and CountOnly are mutually exclusive' }
        $parts=@("SELECT 'finding_aid' AS kind,m.aid AS key,count(*) AS total,count(d.node_id) AS linked_descriptions,coalesce(sum(d.objects),0) AS digital_objects FROM matched m LEFT JOIN digital d ON d.node_id=m.id GROUP BY m.aid")
        if ($Query) {
            $term=if($Phrase){'"'+($words -join ' ')+'"'}else{($words | ForEach-Object {'"'+$_+'"'}) -join ' OR '}
            $fields=@('title','hierarchy','description','terms','signature','date_text')
            if ($SearchScope -eq 'Direct') {$fields=@($fields | Where-Object {$_ -ne 'hierarchy'})}
            if ($SearchScope -ne 'Legacy') {$fields+=@('access_notes','use_notes','aspace_uri')}
            if ($SearchScope -eq 'Global') {$fields+='mets_title'}
            foreach ($field in $fields) {
                $table=if($field -in @('access_notes','use_notes','aspace_uri')){'catalogue_extra_fts'}else{'catalogue_fts'}
                $param="stat_$field"
                if ($field -eq 'mets_title') {
                    $ids="SELECT d.node_id FROM catalogue_mets_fts f JOIN catalogue_mets_titles t ON t.id=f.rowid JOIN digital_objects d ON d.path=t.path WHERE catalogue_mets_fts MATCH @$param AND d.status='exact' AND d.node_id IS NOT NULL"
                    $params[$param]=$term
                } else {
                    $ids="SELECT rowid FROM $table WHERE $table MATCH @$param"
                    $params[$param]="${field} : ($term)"
                }
                $parts+="SELECT 'field' AS kind,'$field' AS key,count(*) AS total,NULL AS linked_descriptions,NULL AS digital_objects FROM matched WHERE id IN ($ids)"
            }
        }
        $sql="WITH matched AS MATERIALIZED (SELECT n.id,n.aid FROM nodes n $join WHERE $($where -join ' AND ')), digital AS MATERIALIZED (SELECT node_id,count(*) AS objects FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL GROUP BY node_id) $($parts -join ' UNION ALL ') ORDER BY kind,total DESC,key"
        Invoke-RacSql $sql $params
        return
    }
    if ($CountOnly) { $count=Invoke-RacSql "SELECT count(*) AS total FROM nodes n $join WHERE $($where -join ' AND ')" $params; return [long]$count.total }
    $params.limit = $Limit
    $sql = "SELECT n.*, $score AS score, f.blob, f.xml_status, f.header_status FROM nodes n JOIN findings f ON f.aid=n.aid $join WHERE $($where -join ' AND ') ORDER BY $order LIMIT @limit"
    foreach ($r in @(Invoke-RacSql $sql $params)) {
        $expanded=Expand-RacRow $r
        if ($historical) { $expanded | Add-Member -NotePropertyName archival_dates -NotePropertyValue @(Get-RacCatalogueDate -Id $r.id) }
        $expanded
    }
}

function Get-RacCatalogueDate {
    <#
    .SYNOPSIS
    Returns each original EAD date field with precision, uncertainty and typed search bounds (schema 2).
    .DESCRIPTION
    LowerBound and UpperBound are inclusive calendar bounds, not asserted dates. ExactDate is populated only for single-day fields, including explicitly uncertain fields. Dates are timezone-free; no time-of-day inference.
    #>
    [CmdletBinding(DefaultParameterSetName='Id')]
    param([Parameter(Mandatory,Position=0,ParameterSetName='Id')][ValidateRange(1,9223372036854775807)][long]$Id,
          [Parameter(Mandatory,ValueFromPipeline,ParameterSetName='Object')][ValidateNotNull()][psobject]$InputObject)
    process {
        $ErrorActionPreference='Stop'
        if (-not $script:RacMeta -or $script:RacMeta.schema -ne '2') { throw 'Historical date search requires catalogue schema 2' }
        $node=Resolve-RacExplorerRow -Id $Id -InputObject $InputObject
        $raw=ConvertFrom-RacJson $node.raw_fields
        foreach ($d in @(Invoke-RacSql 'SELECT * FROM archival_date_fields WHERE node_id=@id ORDER BY ordinal' @{id=$node.id})) {
            $lower=$null; $upper=$null; $exact=$null
            if ($null -ne $d.lower_bound) {
                $lower=[datetime]::ParseExact($d.lower_bound,'yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture)
                $upper=[datetime]::ParseExact($d.upper_bound,'yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture)
                if ($lower -eq $upper -and $d.start_precision -eq 'day' -and $d.end_precision -eq 'day') { $exact=$lower }
            }
            $original=$raw.dates[[int]$d.ordinal]
            [pscustomobject]@{node_id=$node.id;ordinal=$d.ordinal;classification=$d.classification;LowerBound=$lower;UpperBound=$upper;ExactDate=$exact;start_precision=$d.start_precision;end_precision=$d.end_precision;certainty=$d.certainty;date_type=$d.date_type;original_text=$original.value;original_attributes=$original.attributes}
        }
    }
}
