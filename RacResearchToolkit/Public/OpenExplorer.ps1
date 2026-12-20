function Open-RacExplorer {
    <#
    .SYNOPSIS
    Opens or returns a shareable HTTPS research link. No catalogue download is initiated.
    #>
    [CmdletBinding()]
    param(
        [ValidateSet('Search','Visual','Timeline')][string]$View = 'Search',
        [string]$Query,
        [ValidateSet('Legacy','Global','Direct')][string]$SearchScope = 'Legacy',
        [switch]$AllFields,
        [switch]$Phrase,
        [switch]$IncludeResources,
        [datetime]$Date,
        [datetime]$DateFrom,
        [datetime]$DateTo,
        [ValidateSet('Overlap','Contained','Exact')][string]$DateMatch = 'Overlap',
        [ValidateRange(0,3660)][int]$DaysBefore = 7,
        [ValidateRange(0,3660)][int]$DaysAfter = 7,
        [ValidateSet('Decade','Year','Month','Day')][string]$Zoom = 'Day',
        [string]$Aid, [string]$Component, [string]$ArchivesSpaceUri,
        [long]$Node,
        [ValidatePattern('^catalogue-[A-Za-z0-9._-]+$')][string]$Catalogue,
        [ValidateSet('Treemap','Sunburst')][string]$Chart = 'Treemap',
        [ValidateSet('Descriptions','Mets','Ratio')][string]$Weight = 'Descriptions',
        [switch]$DigitalOnly,
        [switch]$AsUrl,
        [Parameter(ValueFromPipeline)][psobject]$InputObject
    )
    process {
        $p = [ordered]@{v='1'; view=$View.ToLowerInvariant()}
        if ($Catalogue) { $p.catalogue=$Catalogue }
        if ($DigitalOnly) { $p.digital='only' }
        if ($View -eq 'Visual') {
            $p.chart=$Chart.ToLowerInvariant(); $p.weight=$Weight.ToLowerInvariant()
            if ($Aid) { $p.aid=if ($Aid.EndsWith('.xml',[StringComparison]::Ordinal)) { $Aid } else { $Aid+'.xml' } }; if ($Component) { $p.component=$Component }; if ($ArchivesSpaceUri) { $p.uri=$ArchivesSpaceUri }
            if ($null -ne $InputObject) {
                foreach ($pair in @(@('aid','aid'),@('component','component_id'),@('uri','aspace_uri'))) {
                    $prop=$InputObject.PSObject.Properties[$pair[1]]
                    if ($prop -and $prop.Value) { $p[$pair[0]]=[string]$prop.Value }
                }
                if (-not $p.Contains('component') -and -not $p.Contains('uri')) { $kind=$InputObject.PSObject.Properties['kind']; if (-not ($kind -and $kind.Value -eq 'resource' -and $p.Contains('aid'))) { throw 'Pipeline object lacks stable component/ArchivesSpace identity. Specify an explicit pinned -Node instead.' } }
            }
            if ($PSBoundParameters.ContainsKey('Node')) { if ($Node -lt 1 -or $Node -gt 9007199254740991 -or -not $Catalogue) { throw 'A positive -Node requires -Catalogue.' }; $p.node=$Node }
        } else {
            if ($Query) { $p.q=$Query }
            $p.scope=if ($AllFields) { 'global' } else { $SearchScope.ToLowerInvariant() }
            $p.phrase=([bool]$Phrase).ToString().ToLowerInvariant()
            $p.resources=([bool]($IncludeResources -or $p.scope -eq 'global')).ToString().ToLowerInvariant()
            $p.dateMatch=$DateMatch.ToLowerInvariant()
            if ($View -eq 'Timeline') {
                if ($PSBoundParameters.ContainsKey('Date')) { $p.event=$Date.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture) }
                if ($PSBoundParameters.ContainsKey('DateFrom') -or $PSBoundParameters.ContainsKey('DateTo')) { throw 'Use -Date with Timeline.' }
                $p.before=$DaysBefore; $p.after=$DaysAfter; $p.zoom=$Zoom.ToLowerInvariant()
            } else {
                if ($PSBoundParameters.ContainsKey('Date')) {
                    if ($PSBoundParameters.ContainsKey('DateFrom') -or $PSBoundParameters.ContainsKey('DateTo')) { throw 'Use -Date or -DateFrom/-DateTo.' }
                    $p.from=$Date.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture); $p.to=$p.from
                } else {
                    if ($PSBoundParameters.ContainsKey('DateFrom')) { $p.from=$DateFrom.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture) }
                    if ($PSBoundParameters.ContainsKey('DateTo')) { $p.to=$DateTo.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture) }
                    if ($p.Contains('from') -and $p.Contains('to') -and $p.from -gt $p.to) { throw 'Invalid date range.' }
                }
                if ($Aid) { $p.aid=$Aid }
                if ($Query -or $p.Contains('from') -or $p.Contains('to') -or $Aid -or $DigitalOnly) { $p.autorun='true' }
            }
        }
        $pairs=foreach ($key in $p.Keys) { [uri]::EscapeDataString([string]$key)+'='+[uri]::EscapeDataString([string]$p[$key]) }
        $url='https://newyear2006.github.io/rac-research-toolkit/?'+($pairs -join '&')
        if ($AsUrl) { $url } else { Start-Process $url }
    }
}
