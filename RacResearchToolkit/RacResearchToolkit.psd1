@{
    RootModule = 'RacResearchToolkit.psm1'
    ModuleVersion = '0.3.0'
    GUID = '3b98be1b-8425-4e31-bd8a-051a2ca1c329'
    Author = 'RAC Research Toolkit contributors'
    Description = 'Read-only catalogue metadata research; independent of RAC.'
    PowerShellVersion = '7.4'
    CompatiblePSEditions = @('Core')
    FunctionsToExport = @('Connect-RacCatalogue','Disconnect-RacCatalogue','Get-RacCatalogueInfo','Get-RacCatalogueStatistics','Search-RacCatalogue','Get-RacCatalogueDate','Get-RacFindingAid','Get-RacArchivalObject','Get-RacDigitalObject','Get-RacCatalogueRelease','Get-RacLocalCatalogue','Test-RacCatalogue','Update-RacCatalogue','Install-RacCatalogueProvider','Get-RacCatalogueNode','Get-RacCatalogueChild','Get-RacCatalogueAncestor','Export-RacResearchSelection','Import-RacResearchSelection','Open-RacExplorer')
    CmdletsToExport = @()
    VariablesToExport = @()
    AliasesToExport = @()
    PrivateData = @{ PSData = @{ Prerelease = 'preview1'; ProjectUri = 'https://github.com/newyear2006/rac-research-toolkit' } }
}
