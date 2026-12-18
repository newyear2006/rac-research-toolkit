#Requires -Version 7.4
[CmdletBinding()]param([Parameter(Mandatory)][string]$Root,[Parameter(Mandatory)][string]$OutputPath)
$ErrorActionPreference='Stop'
$root=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Root)
if(Test-Path -LiteralPath $root){throw 'Use a fresh test directory'}
Import-Module RacResearchToolkit -ErrorAction Stop
$provider=Join-Path $root 'provider'
$version='catalogue-2026-12-18-v1'
$sha='9cb902b64b99642937a8a045ef7a4ede6ce36f427add8a036c69f1660fdf5954'
$checks=[ordered]@{}
try{
    Update-RacCatalogue -Version $version -Root $root -WhatIf
    if(Test-Path -LiteralPath $root){throw 'WhatIf created files'}; $checks.what_if=$true
    $p=Install-RacCatalogueProvider -Destination $provider
    if(-not $p.Downloaded -or -not $p.Verified){throw 'First provider install failed'}; $checks.provider_first=$p
    $p2=Install-RacCatalogueProvider -Destination $provider
    if($p2.Downloaded -or -not $p2.Verified){throw 'Provider cache failed'}; $checks.provider_reuse=$p2
    $list=@(Get-RacCatalogueRelease); if($version -cnotin @($list.tag_name)){throw 'Release listing missing pinned release'}; $checks.release_list=$true
    $a=Update-RacCatalogue -Version $version -Root $root -ProviderPath $provider -NoActivate
    if(-not $a.Downloaded -or $a.Activated -or $a.Rows -ne 683644 -or $a.Sha256 -cne $sha){throw 'First catalogue installation failed'}; $checks.catalogue_first=$a
    if(Test-Path -LiteralPath (Join-Path $root 'active-catalogue.txt')){throw 'NoActivate changed marker'}; $checks.no_activate=$true
    $b=Update-RacCatalogue -Version $version -Root $root -ProviderPath $provider
    if($b.Downloaded -or -not $b.Activated -or $a.Path -cne $b.Path){throw 'Catalogue cache failed'}; $checks.catalogue_reuse=$b
    $local=@(Get-RacLocalCatalogue -Root $root)
    if($local.Count -ne 1 -or -not $local[0].Active -or -not $local[0].Present){throw 'Local inventory failed'}; $checks.local_inventory=$local
    $t=Test-RacCatalogue -Root $root -ProviderPath $provider
    if($t.Sha256 -cne $sha -or $t.Rows -ne 683644){throw 'Local validation failed'}; $checks.local_validation=$t
    $info=Connect-RacCatalogue -Root $root -ProviderPath $provider
    $rows=@(Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197)
    if($rows.Count -ne 1 -or $rows[0].aspace_uri -cne '/repositories/2/archival_objects/66306'){throw 'Signature search failed'}; $checks.signature=$rows[0].aspace_uri
    Disconnect-RacCatalogue
    # Alter only a tiny manifest in the disposable test root, never the database.
    $mp=Join-Path (Split-Path -Parent $b.Path) 'catalogue-manifest.json'; $original=[IO.File]::ReadAllBytes($mp)
    try{
        [IO.File]::AppendAllText($mp,"`n")
        $caught=$false; try{$null=Update-RacCatalogue -Version $version -Root $root -ProviderPath $provider}catch{if($_.Exception.Message -notlike '*SHA-256 mismatch*'){throw};$caught=$true}
        if(-not $caught){throw 'Corrupt manifest accepted'}
        if((Get-Content (Join-Path $root 'active-catalogue.txt') -Raw).Trim() -cne $version){throw 'Active marker changed on failure'}
        $checks.corrupt_manifest_rejected=$true
    }finally{[IO.File]::WriteAllBytes($mp,$original)}
    if((Get-FileHash -LiteralPath $b.Path -Algorithm SHA256).Hash -ine $sha){throw 'Database bytes changed'}; $checks.final_hash=$sha
    $checks.status='passed'
}catch{$checks.status='failed';$checks.error=$_.Exception.Message;throw}
finally{Disconnect-RacCatalogue; $checks | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $OutputPath -Encoding utf8}
