function Install-RacCatalogueProvider {
    <#
    .SYNOPSIS
    Installs a verified prebuilt SQLite provider from the immutable toolkit release. No local SDK or Python needed.
    #>
    [CmdletBinding(SupportsShouldProcess)]param([string]$Destination)
    $ErrorActionPreference='Stop'
    $arch=[Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString().ToLowerInvariant()
    if($arch -ne 'x64'){throw 'Prebuilt provider preview supports x64 only; use the existing SDK installer on other architectures.'}
    $rid=if($IsWindows){'win-x64'}elseif($IsLinux){'linux-x64'}else{throw 'Unsupported OS'}
    $tag='sqlite-provider-10.0.16-r1'; $native=if($IsWindows){'e_sqlite3.dll'}else{'libe_sqlite3.so'}
    if(-not $Destination){$Destination=Join-Path $HOME ".rac-research-toolkit/provider/10.0.16-$rid"}
    $Destination=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
    if(-not $PSCmdlet.ShouldProcess($Destination,'Install verified prebuilt SQLite provider')){return}
    $r=Get-RacReleaseRecord 'rac-research-toolkit' $tag
    $parent=Split-Path -Parent $Destination; $null=New-Item -ItemType Directory -Force -Path $parent
    $stage=Join-Path $parent ".staging-$([guid]::NewGuid().ToString('N'))"; $null=New-Item -ItemType Directory -Path $stage
    try{
        $a=Get-RacAsset $r "provider-$rid.json" 'rac-research-toolkit'; if($a.Bytes -gt 1048576){throw 'Provider manifest too large'}
        $mp=Join-Path $stage 'provider-manifest.json'; Save-RacAsset $a $mp
        $m=Get-Content -LiteralPath $mp -Raw | ConvertFrom-Json -AsHashtable
        if($m.tag -cne $tag -or $m.rid -cne $rid -or $m.microsoft_data_sqlite -cne '10.0.16' -or $m.sqlitepclraw -cne '2.1.14' -or $m.toolkit_commit -cnotmatch '^[0-9a-f]{40}$'){throw 'Incompatible provider manifest'}
        $required=@('SQLitePCLRaw.core.dll','SQLitePCLRaw.provider.e_sqlite3.dll','Microsoft.Data.Sqlite.dll',$native)
        foreach($n in $required){if(-not $m.files.Contains($n)){throw "Missing provider file: $n"}}
        foreach($n in $m.files.Keys){if($n -cnotin $required -and $n -cnotmatch '^notice-[A-Za-z0-9._-]+$'){throw "Unexpected provider file: $n"}}
        $zipAsset=Get-RacAsset $r "provider-$rid.zip" 'rac-research-toolkit'
        if($zipAsset.Sha256 -cne $m.archive.sha256 -or $zipAsset.Bytes -ne $m.archive.bytes){throw 'Provider ZIP metadata mismatch'}
        $downloaded=$false
        if(Test-Path -LiteralPath $Destination){
            Assert-RacFileHash (Join-Path $Destination 'provider-manifest.json') $a.Sha256 $a.Bytes
            foreach($n in $m.files.Keys){Assert-RacFileHash (Join-Path $Destination $n) $m.files[$n].sha256 $m.files[$n].bytes}
        }else{
            $zip=Join-Path $stage 'provider.zip'; Save-RacAsset $zipAsset $zip
            Expand-RacCheckedZip $zip $stage $m.files; Remove-Item -LiteralPath $zip -Force
            [IO.Directory]::Move($stage,$Destination); $downloaded=$true
        }
        [pscustomobject]@{Path=$Destination;Version=$tag;Runtime=$rid;Downloaded=$downloaded;Verified=$true}
    }finally{if(Test-Path -LiteralPath $stage){Remove-Item -LiteralPath $stage -Recurse -Force}}
}
