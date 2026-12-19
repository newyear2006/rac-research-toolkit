function Connect-RacCatalogue {
    <#
    .SYNOPSIS
    Opens a verified schema-1 or schema-2 local catalogue read-only. Does not download or modify files.
    .PARAMETER Path
    Path to catalogue.sqlite.
    .PARAMETER ProviderPath
    Optional directory containing the locally installed SQLite provider.
    #>
    [CmdletBinding()]
    param([Parameter(Position=0)][string]$Path,[string]$ProviderPath,[string]$Root)
    $ErrorActionPreference = 'Stop'
    if (-not $Path) { $Path = Get-RacActiveCataloguePath $Root }
    $file = Get-Item -LiteralPath $Path
    if ($file.PSIsContainer -or $file.Length -eq 0) { throw 'Expected a non-empty database file' }
    Initialize-RacProvider $ProviderPath
    Disconnect-RacCatalogue
    $builder = [Microsoft.Data.Sqlite.SqliteConnectionStringBuilder]::new()
    $builder.DataSource = $file.FullName
    $builder.Mode = [Microsoft.Data.Sqlite.SqliteOpenMode]::ReadOnly
    $builder.Pooling = $false
    $script:RacConnection = [Microsoft.Data.Sqlite.SqliteConnection]::new($builder.ToString())
    try {
        $script:RacConnection.Open()
        $cmd = $script:RacConnection.CreateCommand()
        try { $cmd.CommandText = 'PRAGMA query_only=ON'; $null = $cmd.ExecuteNonQuery() } finally { $cmd.Dispose() }
        $meta = @{}
        foreach ($r in Invoke-RacSql 'SELECT key,value FROM meta') { $meta[$r.key] = $r.value }
        if ($meta.schema -cnotin @('1','2') -or $meta.status -notin @('complete','complete_with_documented_repairs') -or $meta.source_commit -cnotmatch '^[0-9a-f]{40}$') { throw 'Unsupported or incomplete catalogue' }
        $null = Invoke-RacSql "SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH 'catalogue' LIMIT 1"
        if ($meta.schema -ceq '2') {
            $null = Invoke-RacSql 'SELECT node_id,ordinal,lower_bound,upper_bound,start_precision,end_precision,certainty,date_type,classification FROM archival_date_fields LIMIT 0'
            $null = Invoke-RacSql 'SELECT t.id,d.title,d.status,d.node_id FROM catalogue_mets_titles t JOIN digital_objects d ON d.path=t.path LIMIT 0'
            foreach ($table in @('catalogue_extra_fts','catalogue_mets_fts')) {
                $null = Invoke-RacSql "SELECT rowid FROM $table WHERE $table MATCH 'zzracnonexistenttokenzz' LIMIT 1"
            }
        }
        $script:RacMeta = $meta
        $script:RacPath = $file.FullName
        Get-RacCatalogueInfo
    } catch { Disconnect-RacCatalogue; throw }
}
function Disconnect-RacCatalogue {
    <#
    .SYNOPSIS
    Closes the local catalogue connection.
    #>
    [CmdletBinding()]param()
    if ($script:RacConnection) { $script:RacConnection.Dispose() }
    $script:RacConnection = $null; $script:RacMeta = $null; $script:RacPath = $null
}
function Get-RacCatalogueInfo {
    <#
    .SYNOPSIS
    Returns source commit, schema and SQLite runtime information.
    #>
    [CmdletBinding()]param()
    if (-not $script:RacConnection) { throw 'Connect-RacCatalogue first.' }
    [pscustomobject]@{Path=$script:RacPath; Schema=$script:RacMeta.schema; Status=$script:RacMeta.status; SourceCommit=$script:RacMeta.source_commit; SQLiteVersion=(Invoke-RacSql 'SELECT sqlite_version() AS version').version; ReadOnly=$true; OnlineStatus='not_verified'}
}
