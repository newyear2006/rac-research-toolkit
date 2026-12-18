#Requires -Version 7.4
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Database,[Parameter(Mandatory)][string]$Provider,[Parameter(Mandatory)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$null = New-Item -ItemType Directory -Force -Path $OutputDirectory
Import-Module RacResearchToolkit -ErrorAction Stop
$info = Connect-RacCatalogue -Path $Database -ProviderPath $Provider
$info | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'runtime.json') -Encoding utf8
$cases = @(
    @{Name='signature'; PS=@{FindingAid='FA057';Box='13';Folder='197'}; Py=@('--aid','FA057','--box','13','--folder','197')},
    @{Name='nelson-1947'; PS=@{Query='Nelson Rockefeller';YearFrom=1947;YearTo=1947;Limit=30}; Py=@('Nelson Rockefeller','--year-from','1947','--year-to','1947','--limit','30')},
    @{Name='sam-phrase'; PS=@{Query='Sam Murray';Phrase=$true;Limit=50}; Py=@('Sam Murray','--phrase','--limit','50')},
    @{Name='unicode'; PS=@{Query='Müller';Limit=20}; Py=@('Müller','--limit','20')},
    @{Name='unlinked'; PS=@{Query='Nelson Rockefeller';Mets='Unlinked';Limit=20}; Py=@('Nelson Rockefeller','--mets','unlinked','--limit','20')},
    @{Name='unknown-dates'; PS=@{FindingAid='FA057';Level='file';YearFrom=1947;YearTo=1947;IncludeUnknownDates=$true;Limit=30}; Py=@('--aid','FA057','--level','file','--year-from','1947','--year-to','1947','--include-unknown-dates','--limit','30')},
    @{Name='resources'; PS=@{FindingAid='FA057';IncludeResources=$true;Limit=10}; Py=@('--aid','FA057','--include-resources','--limit','10')},
    @{Name='no-match'; PS=@{FindingAid='FA000000-NotExisting';Limit=10}; Py=@('--aid','FA000000-NotExisting','--limit','10')}
)
try {
    foreach ($case in $cases) {
        $options = $case.PS; $limit = if ($options.ContainsKey('Limit')) { $options.Limit } else { 20 }
        $rows = @(Search-RacCatalogue @options)
        $result = @{source_commit=$info.SourceCommit;returned=$rows.Count;limit=$limit;results=$rows}
        $result | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath (Join-Path $OutputDirectory "$($case.Name)-ps.json") -Encoding utf8
        $arguments = $case.Py
        & python (Join-Path $PSScriptRoot '../scripts/search_catalogue.py') --db $Database @arguments --json > (Join-Path $OutputDirectory "$($case.Name)-py.json")
        if ($LASTEXITCODE -ne 0) { throw "Python query failed: $($case.Name)" }
    }
    & python (Join-Path $PSScriptRoot 'compare_rac_clients.py') $OutputDirectory
    if ($LASTEXITCODE -ne 0) { throw 'Cross-language comparison failed' }
} finally { Disconnect-RacCatalogue }
