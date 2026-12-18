function Get-RacCatalogueRelease {
    <#
    .SYNOPSIS
    Lists published immutable catalogue releases from the official project data repository, or resolves an explicit tag.
    #>
    [CmdletBinding()]param([ValidatePattern('^catalogue-\d{4}-\d{2}-\d{2}-v[1-9]\d*$')][string]$Version)
    $ErrorActionPreference='Stop'
    if ($Version) { Get-RacReleaseRecord 'rac-research-data' $Version; return }
    $headers=@{Accept='application/vnd.github+json';'X-GitHub-Api-Version'='2022-11-28'}
    $all=[Collections.Generic.List[object]]::new()
    for($page=1;$page -le 20;$page++) {
        $response=Invoke-RestMethod -Uri "https://api.github.com/repos/newyear2006/rac-research-data/releases?per_page=100&page=$page" -Headers $headers
        $batch=@($response)
        # Invoke-RestMethod may return an array as one pipeline object; foreach enumerates it.
        foreach($r in $batch){ if($r.tag_name -cmatch '^catalogue-\d{4}-\d{2}-\d{2}-v[1-9]\d*$' -and -not $r.draft -and -not $r.prerelease -and $r.immutable -eq $true){$all.Add($r)} }
        if($batch.Count -lt 100){ break }; if($page -eq 20){throw 'Release pagination limit reached'}
    }
    $all | Sort-Object @{Expression={$_.tag_name.Substring(10,10)};Descending=$true},@{Expression={[long]($_.tag_name -split '-v')[-1]};Descending=$true}
}
function Get-RacLocalCatalogue {
    <#
    .SYNOPSIS
    Lists locally installed versions without networking. Presence does not imply a fresh integrity check.
    #>
    [CmdletBinding()]param([string]$Root)
    $base=Get-RacHomePath $Root; $dir=Join-Path $base 'catalogues'; $active=$null
    if(Test-Path -LiteralPath (Join-Path $base 'active-catalogue.txt')){$active=(Get-Content -LiteralPath (Join-Path $base 'active-catalogue.txt') -Raw).Trim()}
    if(-not (Test-Path -LiteralPath $dir)){return}
    foreach($d in Get-ChildItem -LiteralPath $dir -Directory | Sort-Object Name){
        if($d.Name -cnotmatch '^catalogue-\d{4}-\d{2}-\d{2}-v[1-9]\d*$'){continue}
        $db=Join-Path $d.FullName 'catalogue.sqlite'; $manifest=Join-Path $d.FullName 'catalogue-manifest.json'
        [pscustomobject]@{Version=$d.Name;Active=($d.Name -ceq $active);Path=$db;Present=((Test-Path -LiteralPath $db -PathType Leaf) -and (Test-Path -LiteralPath $manifest -PathType Leaf));VerifiedNow=$false}
    }
}
function Test-RacCatalogue {
    <#
    .SYNOPSIS
    Checks local catalogue bytes against its saved manifest, metadata, read-only SQLite checks and FTS query. No networking.
    #>
    [CmdletBinding()]param([string]$Path,[string]$Root,[string]$ProviderPath,[switch]$Full)
    $ErrorActionPreference='Stop'
    if(-not $Path){$Path=Get-RacActiveCataloguePath $Root}
    $Path=(Get-Item -LiteralPath $Path).FullName
    $m=Get-Content -LiteralPath (Join-Path (Split-Path -Parent $Path) 'catalogue-manifest.json') -Raw | ConvertFrom-Json -AsHashtable
    Invoke-RacCatalogueValidation $Path $m $ProviderPath -Full:$Full
}
function Update-RacCatalogue {
    <#
    .SYNOPSIS
    Installs a published immutable catalogue by tag (latest catalogue tag by default). Reuses verified bytes and preserves history.
    .PARAMETER NoActivate
    Install and verify without changing the active catalogue marker.
    #>
    [CmdletBinding(SupportsShouldProcess)]param([ValidatePattern('^catalogue-\d{4}-\d{2}-\d{2}-v[1-9]\d*$')][string]$Version,[string]$Root,[string]$ProviderPath,[switch]$NoActivate)
    $ErrorActionPreference='Stop'
    if(-not $PSCmdlet.ShouldProcess($(if($Version){$Version}else{'latest catalogue'}),'Download if needed, verify and install')){return}
    $base=Get-RacHomePath $Root
    if(-not $Version){$latest=Get-RacCatalogueRelease | Select-Object -First 1; if(-not $latest){throw 'No immutable catalogue release found'}; $Version=$latest.tag_name}
    $r=Get-RacReleaseRecord 'rac-research-data' $Version
    Initialize-RacProvider $ProviderPath
    $parent=Join-Path $base 'catalogues'; $null=New-Item -ItemType Directory -Force -Path $parent
    $target=Join-Path $parent $Version; $stage=Join-Path $parent ".staging-$([guid]::NewGuid().ToString('N'))"
    $null=New-Item -ItemType Directory -Path $stage
    try {
        $m=Get-RacCatalogueManifest $r $stage
        $downloaded=$false
        if(Test-Path -LiteralPath $target){
            $db=Join-Path $target 'catalogue.sqlite'
            $a=Get-RacAsset $r 'catalogue-manifest.json' 'rac-research-data'
            Assert-RacFileHash (Join-Path $target 'catalogue-manifest.json') $a.Sha256 $a.Bytes
            $result=Invoke-RacCatalogueValidation $db $m $ProviderPath
        }else{
            $zip=Join-Path $stage 'catalogue.sqlite.zip'; Save-RacAsset (Get-RacAsset $r 'catalogue.sqlite.zip' 'rac-research-data') $zip
            Expand-RacCheckedZip $zip $stage @{'catalogue.sqlite'=$m.database}
            Remove-Item -LiteralPath $zip -Force
            $result=Invoke-RacCatalogueValidation (Join-Path $stage 'catalogue.sqlite') $m $ProviderPath -Full
            [IO.Directory]::Move($stage,$target); $downloaded=$true; $result.Path=Join-Path $target 'catalogue.sqlite'
        }
        if(-not $NoActivate){Set-RacActiveCatalogue $base $Version}
        $result | Add-Member -NotePropertyMembers @{Downloaded=$downloaded;Activated=(-not $NoActivate)}
        $result
    }finally{if(Test-Path -LiteralPath $stage){Remove-Item -LiteralPath $stage -Recurse -Force}}
}
