function Get-RacHomePath {
    param([string]$Root)
    if (-not $Root) { $Root = Join-Path $HOME '.rac-research-toolkit' }
    $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Root)
}
function Get-RacReleaseRecord {
    param([string]$Repository,[string]$Tag)
    $headers=@{Accept='application/vnd.github+json';'X-GitHub-Api-Version'='2022-11-28'}
    $r=Invoke-RestMethod -Uri "https://api.github.com/repos/newyear2006/$Repository/releases/tags/$Tag" -Headers $headers -ErrorAction Stop
    if ($r.tag_name -cne $Tag -or $r.draft -or $r.prerelease -or $r.immutable -ne $true) { throw "Not a published immutable release: $Tag" }
    $r
}
function Get-RacAsset {
    param($Release,[string]$Name,[string]$Repository)
    $a=@($Release.assets | Where-Object name -CEQ $Name)
    if ($a.Count -ne 1 -or $a[0].state -ne 'uploaded' -or $a[0].digest -cnotmatch '^sha256:[0-9a-f]{64}$' -or $a[0].size -le 0) { throw "Invalid asset metadata: $Name" }
    $url="https://github.com/newyear2006/$Repository/releases/download/$($Release.tag_name)/$Name"
    if ($a[0].browser_download_url -cne $url) { throw 'Unexpected release asset URL' }
    [pscustomobject]@{Url=$url; Sha256=$a[0].digest.Substring(7); Bytes=[long]$a[0].size}
}
function Assert-RacFileHash {
    param([string]$Path,[string]$Sha256,[long]$Bytes)
    if ($Sha256 -cnotmatch '^[0-9a-f]{64}$' -or $Bytes -le 0) { throw 'Invalid expected file metadata' }
    $f=Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($f.PSIsContainer -or $f.Length -ne $Bytes -or (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ine $Sha256) { throw "Size or SHA-256 mismatch: $Path" }
}
function Save-RacAsset {
    param($Asset,[string]$Path)
    Invoke-WebRequest -Uri $Asset.Url -OutFile $Path -ErrorAction Stop
    Assert-RacFileHash $Path $Asset.Sha256 $Asset.Bytes
}
function Get-RacCatalogueManifest {
    param($Release,[string]$Stage)
    $a=Get-RacAsset $Release 'catalogue-manifest.json' 'rac-research-data'
    if ($a.Bytes -gt 1048576) { throw 'Manifest too large' }
    $p=Join-Path $Stage 'catalogue-manifest.json'
    Save-RacAsset $a $p
    $m=Get-Content -LiteralPath $p -Raw | ConvertFrom-Json -AsHashtable
    if ($m.tag -cne $Release.tag_name -or [string]$m.schema_version -cnotin @('1','2') -or $m.source_commit -cnotmatch '^[0-9a-f]{40}$' -or $m.status -notin @('complete','complete_with_documented_repairs') -or $m.database.file -cne 'catalogue.sqlite' -or $m.node_rows -le 0 -or $m.database.bytes -le 0 -or $m.database.sha256 -cnotmatch '^[0-9a-f]{64}$') { throw 'Unsupported or incomplete catalogue manifest' }
    $zip=Get-RacAsset $Release 'catalogue.sqlite.zip' 'rac-research-data'
    if ($zip.Sha256 -cne $m.assets['catalogue.sqlite.zip'].sha256 -or $zip.Bytes -ne $m.assets['catalogue.sqlite.zip'].bytes) { throw 'ZIP metadata disagrees with catalogue manifest' }
    $m
}
function Expand-RacCheckedZip {
    param([string]$Zip,[string]$Destination,[System.Collections.IDictionary]$Files)
    # Exact flat allowlist; never use archive-supplied paths for output.
    $archive=[IO.Compression.ZipFile]::OpenRead($Zip)
    try {
        if ($archive.Entries.Count -ne $Files.Count) { throw 'Unexpected ZIP entry count' }
        $seen=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
        foreach ($e in $archive.Entries) {
            $name=$e.FullName
            if ($name -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or ($name -cnotin @($Files.Keys)) -or -not $seen.Add($name) -or $e.Length -ne $Files[$name].bytes) { throw "Unexpected ZIP entry: $name" }
            $out=Join-Path $Destination $name
            [IO.Compression.ZipFileExtensions]::ExtractToFile($e,$out,$false)
            Assert-RacFileHash $out $Files[$name].sha256 $Files[$name].bytes
        }
    } finally { $archive.Dispose() }
}
function Get-RacActiveCataloguePath {
    param([string]$Root)
    $base=Get-RacHomePath $Root
    $tag=(Get-Content -LiteralPath (Join-Path $base 'active-catalogue.txt') -Raw -ErrorAction Stop).Trim()
    if ($tag -cnotmatch '^catalogue-\d{4}-\d{2}-\d{2}-v[1-9]\d*$') { throw 'Invalid active catalogue marker' }
    Join-Path $base "catalogues/$tag/catalogue.sqlite"
}
function Set-RacActiveCatalogue {
    param([string]$Root,[string]$Tag)
    $tmp=Join-Path $Root "active-$([guid]::NewGuid().ToString('N')).tmp"
    try { [IO.File]::WriteAllText($tmp,$Tag,[Text.UTF8Encoding]::new($false)); [IO.File]::Move($tmp,(Join-Path $Root 'active-catalogue.txt'),$true) }
    finally { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force } }
}
function Invoke-RacCatalogueValidation {
    param([string]$Path,$Manifest,[string]$ProviderPath,[switch]$Full)
    Assert-RacFileHash $Path $Manifest.database.sha256 $Manifest.database.bytes
    Initialize-RacProvider $ProviderPath
    $b=[Microsoft.Data.Sqlite.SqliteConnectionStringBuilder]::new()
    $b.DataSource=$Path; $b.Mode=[Microsoft.Data.Sqlite.SqliteOpenMode]::ReadOnly; $b.Pooling=$false
    $c=[Microsoft.Data.Sqlite.SqliteConnection]::new($b.ToString())
    try {
        $c.Open(); $cmd=$c.CreateCommand()
        try {
            $cmd.CommandText='PRAGMA query_only=ON'; $null=$cmd.ExecuteNonQuery()
            $cmd.CommandText='SELECT key,value FROM meta'; $rd=$cmd.ExecuteReader(); $meta=@{}
            try { while($rd.Read()){ $meta[$rd.GetString(0)]=$rd.GetString(1) } } finally { $rd.Dispose() }
            if ($meta.schema -ne [string]$Manifest.schema_version -or $meta.source_commit -cne $Manifest.source_commit -or $meta.status -cne $Manifest.status) { throw 'Catalogue metadata mismatch' }
            $cmd.CommandText='SELECT count(*) FROM nodes'; if ([long]$cmd.ExecuteScalar() -ne [long]$Manifest.node_rows) { throw 'Node count mismatch' }
            $cmd.CommandText="SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH 'catalogue' LIMIT 1"; $null=$cmd.ExecuteScalar()
            if ($meta.schema -ceq '2') {
                $cmd.CommandText='SELECT node_id,ordinal,lower_bound,upper_bound,start_precision,end_precision,certainty,date_type,classification FROM archival_date_fields LIMIT 0'; $null=$cmd.ExecuteScalar()
                $cmd.CommandText='SELECT t.id,d.title,d.status,d.node_id FROM catalogue_mets_titles t JOIN digital_objects d ON d.path=t.path LIMIT 0'; $null=$cmd.ExecuteScalar()
                foreach ($table in @('catalogue_extra_fts','catalogue_mets_fts')) {
                    $cmd.CommandText="SELECT rowid FROM $table WHERE $table MATCH 'zzracnonexistenttokenzz' LIMIT 1"; $null=$cmd.ExecuteScalar()
                }
            }
            $cmd.CommandText=if($Full){'PRAGMA integrity_check'}else{'PRAGMA quick_check'}
            $rd=$cmd.ExecuteReader(); try { if (-not $rd.Read() -or $rd.GetString(0) -cne 'ok' -or $rd.Read()) { throw 'SQLite integrity check failed' } } finally { $rd.Dispose() }
            $cmd.CommandText='PRAGMA foreign_key_check'; $rd=$cmd.ExecuteReader(); try { if ($rd.Read()) { throw 'Foreign key check failed' } } finally { $rd.Dispose() }
        } finally { $cmd.Dispose() }
    } finally { $c.Dispose() }
    [pscustomobject]@{Path=$Path;Version=$Manifest.tag;SourceCommit=$Manifest.source_commit;Schema=[string]$Manifest.schema_version;Rows=[long]$Manifest.node_rows;Sha256=$Manifest.database.sha256;Integrity=$(if($Full){'integrity_check'}else{'quick_check'});ForeignKeys='ok';FtsQuery='ok';ReadOnly=$true}
}
