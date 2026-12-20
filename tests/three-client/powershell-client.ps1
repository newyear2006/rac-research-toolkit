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
        $schema=(Get-RacCatalogueInfo).Schema
        if ($schema -eq '2') { $queries+=@(Get-Content (Join-Path $PSScriptRoot 'date-queries.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable); $queries+=@(Get-Content (Join-Path $PSScriptRoot 'global-queries.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable) }
        $map=@{search_scope='SearchScope';date='Date';date_from='DateFrom';date_to='DateTo';date_match='DateMatch';query='Query';phrase='Phrase';aid='FindingAid';level='Level';aspace_uri='AspaceUri';year_from='YearFrom';year_to='YearTo';include_unknown_dates='IncludeUnknownDates';box='Box';folder='Folder';mets='Mets';include_resources='IncludeResources';limit='Limit'}
        $results=[ordered]@{}; $dateTotals=[ordered]@{}; $dateDetail=@(); $statistics=[ordered]@{}
        foreach ($q in $queries) {
            $params=@{};foreach ($k in $q.Keys) { if ($map.ContainsKey($k)) { $params[$map[$k]]=$q[$k] } }
            foreach ($k in @('Date','DateFrom','DateTo')) { if ($params.ContainsKey($k)) { $params[$k]=[datetime]::ParseExact($params[$k],'yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture) } }
            $results[$q.name]=@(Search-RacCatalogue @params)
            if ($q.name.StartsWith('date-') -or $q.name.StartsWith('global-')) { $dateTotals[$q.name]=Search-RacCatalogue @params -CountOnly }
            if ($q.name -eq 'signature' -or $q.name.StartsWith('global-') -or $q.name -eq 'date-exact') { $statistics[$q.name]=@(Search-RacCatalogue @params -Statistics) }
            if ($q.name -eq 'date-exact' -and $results[$q.name].Count) {
                $dateDetail=@(foreach($d in @($results[$q.name][0] | Get-RacCatalogueDate)) {
                    if ($null -ne $d.LowerBound -and ($d.LowerBound -isnot [datetime] -or $d.UpperBound -isnot [datetime])) { throw 'Date bounds must be native DateTime' }
                    $lower=if($null -ne $d.LowerBound){$d.LowerBound.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture)}else{$null}
                    $upper=if($null -ne $d.UpperBound){$d.UpperBound.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture)}else{$null}
                    $isExact=$lower -and $lower -eq $upper -and $d.start_precision -eq 'day' -and $d.end_precision -eq 'day'
                    if ($isExact -and $d.ExactDate -isnot [datetime]) { throw 'ExactDate must be native DateTime' }
                    if (-not $isExact -and $null -ne $d.ExactDate) { throw 'Coarse date cannot be ExactDate' }
                    @{node_id=$d.node_id;ordinal=$d.ordinal;classification=$d.classification;lower_bound=$lower;upper_bound=$upper;start_precision=$d.start_precision;end_precision=$d.end_precision;certainty=$d.certainty;date_type=$d.date_type;original_text=$d.original_text;original_attributes=$d.original_attributes}
                })
            }
        }
        if ($schema -eq '2') {
            $aliasCount=Search-RacCatalogue 'Kennedy' -AllFields -IncludeResources -CountOnly
            if ($aliasCount -ne $dateTotals['global-kennedy']) { throw 'AllFields alias count differs' }
        }
        $badCases=if($schema -eq '2'){@(@{Date=[datetime]'1963-11-22';YearFrom=1963},@{Date=[datetime]'1963-11-22';DateFrom=[datetime]'1963-11-21'},@{DateFrom=[datetime]'1964-01-01';DateTo=[datetime]'1963-01-01'},@{Query='Kennedy';DateMatch='Exact'})}else{@(@{Date=[datetime]'1963-11-22'})}
        foreach ($bad in $badCases) {
            $rejected=$false;try { $null=Search-RacCatalogue @bad } catch { $rejected=$true }
            if (-not $rejected) { throw 'Invalid or unsupported date filter accepted' }
        }
        if ($results.signature.Count -ne 1) { throw 'Reference signature must return one row' }
        $r=$results.signature[0];$anc=@($r | Get-RacCatalogueAncestor);$parent=$r.parent_id
        $children=@(Get-RacCatalogueChild -Id $parent -Limit 100)
        $null=@($r,$anc[0]) | Export-RacResearchSelection -Path (Join-Path $Work 'powershell-selection.json') -Label 'Public CI reference selection'
        Save-Json @{queries=$results;statistics=$statistics;dateTotals=$dateTotals;dateDetail=$dateDetail;ancestors=@($anc);children=$children;reference=$r;version=$PSVersionTable.PSVersion.ToString();sqlite=(Get-RacCatalogueInfo).SQLiteVersion} 'powershell.json'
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
