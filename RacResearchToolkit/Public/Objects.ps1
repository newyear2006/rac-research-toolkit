function Get-RacFindingAid {
    <#
    .SYNOPSIS
    Returns resource records and source metadata, optionally for one finding aid.
    #>
    [CmdletBinding()]param([Parameter(Position=0)][Alias('Aid')][string]$FindingAid,[ValidateRange(1,10000)][int]$Limit=20)
    $ErrorActionPreference = 'Stop'
    $params=@{limit=$Limit}; $filter=''
    if ($FindingAid) { $filter='AND n.aid=@aid'; $params.aid=Convert-RacAid $FindingAid }
    foreach ($r in @(Invoke-RacSql "SELECT n.*, NULL AS score,f.blob,f.xml_status,f.header_status FROM nodes n JOIN findings f ON f.aid=n.aid WHERE n.kind='resource' $filter ORDER BY n.aid,n.id LIMIT @limit" $params)) { Expand-RacRow $r }
}
function Get-RacArchivalObject {
    <#
    .SYNOPSIS
    Retrieves archival components by snapshot-local row ID, ArchivesSpace URI, or finding aid and component ID. Nonunique matches are returned, never silently resolved.
    #>
    [CmdletBinding(DefaultParameterSetName='Id')]
    param([Parameter(Mandatory,ParameterSetName='Id',ValueFromPipelineByPropertyName,Position=0)][long]$Id,
          [Parameter(Mandatory,ParameterSetName='Uri')][string]$AspaceUri,
          [Parameter(Mandatory,ParameterSetName='Component')][Alias('Aid')][string]$FindingAid,
          [Parameter(Mandatory,ParameterSetName='Component')][string]$ComponentId)
    process {
        $ErrorActionPreference = 'Stop'
        switch ($PSCmdlet.ParameterSetName) {
            Id {$filter='n.id=@id'; $params=@{id=$Id}}
            Uri {$filter='n.aspace_uri=@uri'; $params=@{uri=$AspaceUri}}
            Component {$filter='n.aid=@aid AND n.component_id=@component'; $params=@{aid=(Convert-RacAid $FindingAid);component=$ComponentId}}
        }
        foreach ($r in @(Invoke-RacSql "SELECT n.*, NULL AS score,f.blob,f.xml_status,f.header_status FROM nodes n JOIN findings f ON f.aid=n.aid WHERE n.kind='component' AND $filter ORDER BY n.aid,n.id" $params)) { Expand-RacRow $r }
    }
}
function Get-RacDigitalObject {
    <#
    .SYNOPSIS
    Returns METS observations by catalogue node ID (including pipeline input) or digital ID. Does not contact RAC.
    #>
    [CmdletBinding(DefaultParameterSetName='Node')]
    param([Parameter(Mandatory,ParameterSetName='Node',ValueFromPipelineByPropertyName,Position=0)][Alias('Id')][long]$NodeId,
          [Parameter(Mandatory,ParameterSetName='Digital')][string]$DigitalId)
    process {
        $ErrorActionPreference='Stop'
        if ($PSCmdlet.ParameterSetName -eq 'Node') { $filter='node_id=@id'; $params=@{id=$NodeId} } else { $filter='digital_id=@id'; $params=@{id=$DigitalId} }
        foreach ($r in Invoke-RacSql "SELECT * FROM digital_objects WHERE $filter ORDER BY path" $params) {
            $r | Add-Member -NotePropertyMembers @{source_url="https://github.com/RockefellerArchiveCenter/data/blob/$($script:RacMeta.source_commit)/$($r.path)";online_status='not_verified'}
            $r
        }
    }
}
function Get-RacCatalogueStatistics {
    <#
    .SYNOPSIS
    Counts description units and METS links independently of online availability.
    #>
    [CmdletBinding()]param()
    $ErrorActionPreference='Stop'
    $r=Invoke-RacSql @'
SELECT (SELECT count(*) FROM nodes) AS node_rows,
 (SELECT count(*) FROM nodes WHERE kind='component') AS components,
 (SELECT count(*) FROM findings) AS resources,
 (SELECT count(*) FROM nodes WHERE kind='component' AND level IN ('file','item')) AS file_item,
 (SELECT count(*) FROM digital_objects) AS mets,
 (SELECT count(*) FROM digital_objects WHERE status='exact') AS mets_exact,
 (SELECT count(DISTINCT node_id) FROM digital_objects) AS distinct_linked_components,
 (SELECT count(*) FROM findings WHERE xml_status='derived_repair') AS repaired_resources
'@
    $r | Add-Member -NotePropertyMembers @{source_commit=$script:RacMeta.source_commit;levels=@(Invoke-RacSql "SELECT level,count(*) AS count FROM nodes WHERE kind='component' GROUP BY level ORDER BY count DESC,level")}
    $r
}
