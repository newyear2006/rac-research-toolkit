param(
    [Parameter(Mandatory)][string]$Database,
    [Parameter(Mandatory)][string]$Provider,
    [Parameter(Mandatory)][string]$Work,
    [Parameter(Mandatory)][ValidateSet('collect','verify')][string]$Mode
)
$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Import-Module (Join-Path $root 'RacResearchToolkit/RacResearchToolkit.psd1') -Force
$null=Connect-RacCatalogue -Path $Database -ProviderPath $Provider
function Save-Json($obj,[string]$name) {
    [IO.File]::WriteAllText((Join-Path $Work $name),(ConvertTo-Json -InputObject $obj -Depth 30),[Text.UTF8Encoding]::new($false))
}
function Ids($rows) { @($rows | ForEach-Object { $_.id }) }
try {
    if ($Mode -eq 'collect') {
        $queries=Get-Content (Join-Path $PSScriptRoot 'queries.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
        $map=@{query='Query';phrase='Phrase';aid='FindingAid';level='Level';aspace_uri='AspaceUri';year_from='YearFrom';year_to='YearTo';include_unknown_dates='IncludeUnknownDates';box='Box';folder='Folder';mets='Mets';include_resources='IncludeResources';limit='Limit'}
        $results=[ordered]@{}
        foreach ($q in $queries) {
            $params=@{};foreach ($k in $q.Keys) { if ($map.ContainsKey($k)) { $params[$map[$k]]=$q[$k] } }
            $results[$q.name]=@(Search-RacCatalogue @params)
        }
        if ($results.signature.Count -ne 1) { throw 'Reference signature must return one row' }
        $r=$results.signature[0];$anc=@($r | Get-RacCatalogueAncestor);$parent=$r.parent_id
        $children=@(Get-RacCatalogueChild -Id $parent -Limit 100)
        $null=@($r,$anc[0]) | Export-RacResearchSelection -Path (Join-Path $Work 'powershell-selection.json') -Label 'Public CI reference selection'
        Save-Json @{queries=$results;ancestors=@($anc);children=$children;reference=$r;version=$PSVersionTable.PSVersion.ToString();sqlite=(Get-RacCatalogueInfo).SQLiteVersion} 'powershell.json'
    } else {
        $results=[ordered]@{}
        foreach ($name in @('python','browser')) {
            $results[$name]=@(Import-RacResearchSelection (Join-Path $Work "$name-selection.json"))
        }
        $rejected=$false
        try { $null=Import-RacResearchSelection (Join-Path $Work 'bad-selection.json') } catch { $rejected=$true }
        if (-not $rejected) { throw 'Tampered selection accepted' }
        Save-Json @{imports=$results;tamperedRejected=$rejected} 'powershell-imports.json'
    }
} finally { Disconnect-RacCatalogue }
