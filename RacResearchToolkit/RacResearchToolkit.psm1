Set-StrictMode -Version Latest
$script:RacConnection = $null
$script:RacMeta = $null
$script:RacPath = $null
foreach ($dir in @('Private','Public')) {
    foreach ($file in Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot $dir) -Filter '*.ps1' -File | Sort-Object Name) { . $file.FullName }
}
$ExecutionContext.SessionState.Module.OnRemove = { if ($script:RacConnection) { $script:RacConnection.Dispose() } }
Export-ModuleMember -Function @('Connect-RacCatalogue','Disconnect-RacCatalogue','Get-RacCatalogueInfo','Get-RacCatalogueStatistics','Search-RacCatalogue','Get-RacCatalogueDate','Get-RacFindingAid','Get-RacArchivalObject','Get-RacDigitalObject','Get-RacCatalogueRelease','Get-RacLocalCatalogue','Test-RacCatalogue','Update-RacCatalogue','Install-RacCatalogueProvider','Get-RacCatalogueNode','Get-RacCatalogueChild','Get-RacCatalogueAncestor','Export-RacResearchSelection','Import-RacResearchSelection','Open-RacExplorer')
