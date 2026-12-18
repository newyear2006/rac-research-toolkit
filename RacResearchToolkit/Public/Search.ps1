function Search-RacCatalogue {
    <#
    .SYNOPSIS
    Search public archival descriptions (not historical document contents).
    .DESCRIPTION
    Literal AND search by default; -Phrase requests adjacent tokens. Dates overlap inclusive bounds. Unknown dates are excluded when filtering unless -IncludeUnknownDates is set. METS evidence is historical and never asserts current availability.
    .EXAMPLE
    Search-RacCatalogue 'Nelson Rockefeller' -YearFrom 1947 -YearTo 1947
    .EXAMPLE
    Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197
    #>
    [CmdletBinding()]
    param(
        [Parameter(Position=0)][ValidateNotNullOrEmpty()][string]$Query,
        [switch]$Phrase,[Alias('Aid')][ValidateNotNullOrEmpty()][string]$FindingAid,
        [ValidateNotNullOrEmpty()][string]$Level,[ValidateNotNullOrEmpty()][string]$AspaceUri,
        [ValidateRange(1,9999)][int]$YearFrom,[ValidateRange(1,9999)][int]$YearTo,[switch]$IncludeUnknownDates,
        [ValidateNotNullOrEmpty()][string]$Box,[ValidateNotNullOrEmpty()][string]$Folder,
        [ValidateSet('Any','Linked','Unlinked')][string]$Mets='Any',[switch]$IncludeResources,[ValidateRange(1,1000)][int]$Limit=20
    )
    $ErrorActionPreference = 'Stop'
    $where = [System.Collections.Generic.List[string]]::new(); $params = @{}
    $join = ''; $order = 'n.aid,n.id'; $score = 'NULL'
    if ($Query) {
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
    foreach ($typ in @('box','folder')) {
        $val = if ($typ -eq 'box') { $Box } else { $Folder }
        if ($val) { $where.Add("EXISTS (SELECT 1 FROM containers c WHERE c.node_id=n.id AND c.type=@${typ}type AND c.value=@$typ)"); $params[$typ]=$val; $params["${typ}type"]=$typ }
    }
    if ($Mets -ne 'Any') { $prefix = if ($Mets -eq 'Unlinked') {'NOT '} else {''}; $where.Add("${prefix}EXISTS (SELECT 1 FROM digital_objects d WHERE d.node_id=n.id)") }
    if (-not $where.Count) { throw 'At least one search/filter required' }
    if (-not $IncludeResources) { $where.Add("n.kind='component'") }
    $params.limit = $Limit
    $sql = "SELECT n.*, $score AS score, f.blob, f.xml_status, f.header_status FROM nodes n JOIN findings f ON f.aid=n.aid $join WHERE $($where -join ' AND ') ORDER BY $order LIMIT @limit"
    foreach ($r in @(Invoke-RacSql $sql $params)) { Expand-RacRow $r }
}
