function Get-RacCatalogueNode {
    <#
    .SYNOPSIS
    Retrieves either a resource or an archival component, with full context.
    .DESCRIPTION
    Pipeline input is checked against the connected snapshot. An explicit -Id is local to that snapshot.
    .EXAMPLE
    Get-RacFindingAid FA057 | Get-RacCatalogueNode
    #>
    [CmdletBinding(DefaultParameterSetName='Id')]
    param([Parameter(Mandatory,Position=0,ParameterSetName='Id')][ValidateRange(1,9223372036854775807)][long]$Id,
          [Parameter(Mandatory,ValueFromPipeline,ParameterSetName='Object')][ValidateNotNull()][psobject]$InputObject)
    process {
        $ErrorActionPreference='Stop'
        $r=Resolve-RacExplorerRow -Id $Id -InputObject $InputObject
        Expand-RacRow $r
    }
}
function Get-RacCatalogueChild {
    <#
    .SYNOPSIS
    Lists direct children of an archival node, not all descendants.
    .DESCRIPTION
    Results are ordered by snapshot-local ID. Pass the last returned ID as -AfterId to read the next page. -CountOnly counts matching direct children after that cursor, without the page limit.
    .EXAMPLE
    Get-RacFindingAid FA057 | Get-RacCatalogueChild | Out-GridView
    .EXAMPLE
    Get-RacCatalogueChild -Id 123 -AfterId 456 -Limit 100
    #>
    [CmdletBinding(DefaultParameterSetName='Id')]
    param([Parameter(Mandatory,Position=0,ParameterSetName='Id')][ValidateRange(1,9223372036854775807)][long]$Id,
          [Parameter(Mandatory,ValueFromPipeline,ParameterSetName='Object')][ValidateNotNull()][psobject]$InputObject,
          [ValidateRange(0,9223372036854775807)][long]$AfterId=0,[ValidateRange(1,1000)][int]$Limit=100,
          [ValidateNotNullOrEmpty()][string]$Level,[switch]$CountOnly)
    process {
        $ErrorActionPreference='Stop'
        $parent=Resolve-RacExplorerRow -Id $Id -InputObject $InputObject
        $params=@{parent=$parent.id;after=$AfterId}; $filter='n.parent_id=@parent AND n.id>@after'
        if ($Level) { $params.level=$Level; $filter+=' AND n.level=@level' }
        if ($CountOnly) {
            $r=Invoke-RacSql "SELECT count(*) AS child_count FROM nodes n WHERE $filter" $params
            [pscustomobject]@{id=$parent.id;aid=$parent.aid;title=$parent.title;child_count=$r.child_count;after_id=$AfterId;level_filter=$Level}
        } else {
            $params.limit=$Limit
            # Close the reader before issuing the enrichment queries.
            foreach ($r in @(Invoke-RacSql "SELECT n.*,NULL AS score,f.blob,f.xml_status,f.header_status FROM nodes n JOIN findings f ON f.aid=n.aid WHERE $filter ORDER BY n.id LIMIT @limit" $params)) { Expand-RacRow $r }
        }
    }
}
function Get-RacCatalogueAncestor {
    <#
    .SYNOPSIS
    Returns the ancestors of a node, from resource to immediate parent.
    .DESCRIPTION
    -Immediate returns only the direct parent. Resource roots return no ancestors.
    .EXAMPLE
    Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197 | Get-RacCatalogueAncestor | Format-Table level,title,signature
    #>
    [CmdletBinding(DefaultParameterSetName='Id')]
    param([Parameter(Mandatory,Position=0,ParameterSetName='Id')][ValidateRange(1,9223372036854775807)][long]$Id,
          [Parameter(Mandatory,ValueFromPipeline,ParameterSetName='Object')][ValidateNotNull()][psobject]$InputObject,[switch]$Immediate)
    process {
        $ErrorActionPreference='Stop'
        $r=Resolve-RacExplorerRow -Id $Id -InputObject $InputObject
        $parents=[Collections.Generic.List[object]]::new()
        $seen=[Collections.Generic.HashSet[long]]::new(); $null=$seen.Add([long]$r.id)
        $parent=$r.parent_id
        while ($null -ne $parent) {
            if (-not $seen.Add([long]$parent)) { throw 'Cycle in catalogue hierarchy' }
            $p=Get-RacExplorerRow $parent
            $parents.Add($p)
            if ($Immediate) { break }
            $parent=$p.parent_id
        }
        $parents.Reverse()
        foreach ($p in $parents) { Expand-RacRow $p }
    }
}
function Export-RacResearchSelection {
    <#
    .SYNOPSIS
    Saves selected catalogue nodes locally as a reproducible JSON research list.
    .DESCRIPTION
    Requires complete catalogue objects from the active snapshot. Deduplicates by node ID. Never overwrites an existing file or writes inside a Git working tree. No network access. The default destination is under the user's private toolkit directory. -WhatIf performs no file writes.
    .EXAMPLE
    Search-RacCatalogue 'Nelson Rockefeller' | Out-GridView -PassThru | Export-RacResearchSelection -Label 'Research 1947'
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param([Parameter(Mandatory,ValueFromPipeline)][ValidateNotNull()][psobject]$InputObject,
          [Parameter(Position=0)][string]$Path,[ValidateLength(0,200)][string]$Label='')
    begin {
        $ErrorActionPreference='Stop'
        $info=Get-RacCatalogueInfo
        $entries=[Collections.Generic.List[object]]::new(); $seen=[Collections.Generic.HashSet[long]]::new(); $failed=$false
        if (-not $Path) { $Path=Join-Path (Join-Path (Get-RacHomePath) 'research') ('selection-'+[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')+'-'+[guid]::NewGuid().ToString('N')+'.json') }
        $Path=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
        Assert-RacResearchPath $Path
        if ([IO.Path]::GetExtension($Path) -ine '.json') { throw 'Selection path must end in .json' }
    }
    process {
        try {
            if ($script:RacMeta.source_commit -cne $info.SourceCommit -or $script:RacPath -cne $info.Path) { throw 'Catalogue connection changed during export' }
            $r=Resolve-RacExplorerRow -InputObject $InputObject
            if ($seen.Add([long]$r.id)) {
                if ($entries.Count -ge 10000) { throw 'Selection limit: 10000 distinct nodes' }
                $entries.Add((Get-RacSelectionEntry $r))
            }
        } catch { $failed=$true; throw }
    }
    end {
        if ($failed -or -not $entries.Count) { throw 'No complete research selection to export' }
        if (Test-Path -LiteralPath $Path) { throw 'Selection file already exists; choose a new filename.' }
        if ($PSCmdlet.ShouldProcess($Path,'Save local research selection')) {
            $sha=(Get-FileHash -LiteralPath $info.Path -Algorithm SHA256).Hash.ToLowerInvariant()
            $doc=[ordered]@{format='rac-research-selection';version=1;schema=$info.Schema;source_commit=$info.SourceCommit;database_sha256=$sha;created_utc=[DateTime]::UtcNow.ToString('o');label=$Label;entries=$entries.ToArray()}
            $json=ConvertTo-Json -InputObject $doc -Depth 10
            if ([Text.Encoding]::UTF8.GetByteCount($json) -gt 10485760) { throw 'Selection exceeds 10 MiB' }
            Assert-RacResearchPath $Path
            $dir=[IO.Path]::GetDirectoryName($Path); $null=[IO.Directory]::CreateDirectory($dir)
            $temp=Join-Path $dir ('.rac-selection-'+[guid]::NewGuid().ToString('N')+'.tmp')
            try {
                [IO.File]::WriteAllText($temp,$json,[Text.UTF8Encoding]::new($false))
                [IO.File]::Move($temp,$Path,$false)
            } finally { if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) } }
            [pscustomobject]@{Path=$Path;Count=$entries.Count;SourceCommit=$info.SourceCommit;Label=$Label}
        }
    }
}
function Import-RacResearchSelection {
    <#
    .SYNOPSIS
    Reopens a local research list against its original catalogue snapshot.
    .DESCRIPTION
    Validates all stored identities before returning any result. Reconstructs fresh native catalogue objects; does not trust titles or signatures from the saved list. Does not download or change the active database.
    .EXAMPLE
    Import-RacResearchSelection C:\temp\research\selection.json | Out-GridView
    #>
    [CmdletBinding()]param([Parameter(Mandatory,Position=0)][string]$Path)
    $ErrorActionPreference='Stop'
    $info=Get-RacCatalogueInfo
    $file=Get-Item -LiteralPath $Path
    if ($file.PSIsContainer -or $file.Length -le 0 -or $file.Length -gt 10485760) { throw 'Expected a non-empty selection JSON file of at most 10 MiB' }
    $doc=Get-Content -LiteralPath $file.FullName -Raw -Encoding utf8 | ConvertFrom-Json -Depth 20
    if ($doc.format -cne 'rac-research-selection' -or $doc.version -ne 1 -or $doc.schema -cne $info.Schema -or $doc.source_commit -cne $info.SourceCommit) { throw 'Selection format or source snapshot mismatch' }
    if ($doc.database_sha256 -cnotmatch '^[0-9a-f]{64}$' -or (Get-FileHash -LiteralPath $info.Path -Algorithm SHA256).Hash -ine $doc.database_sha256) { throw 'Selection database SHA-256 mismatch; open the original database version.' }
    $entries=@($doc.entries)
    if (-not $entries.Count -or $entries.Count -gt 10000) { throw 'Invalid selection count' }
    $validated=[Collections.Generic.List[object]]::new(); $seen=[Collections.Generic.HashSet[long]]::new()
    foreach ($entry in $entries) {
        if ($null -eq $entry) { throw 'Invalid selection entry' }
        $r=Resolve-RacExplorerRow -InputObject $entry
        if (-not $seen.Add([long]$r.id)) { throw 'Duplicate selection entry' }
        $validated.Add($r)
    }
    foreach ($r in $validated) { Expand-RacRow $r }
}
