function Get-RacExplorerRow {
    param([long]$Id)
    $r=Invoke-RacSql 'SELECT n.*,NULL AS score,f.blob,f.xml_status,f.header_status FROM nodes n JOIN findings f ON f.aid=n.aid WHERE n.id=@id' @{id=$Id}
    if ($null -eq $r) { throw "Catalogue node not found: $Id" }
    $r
}
function Resolve-RacExplorerRow {
    param([long]$Id,[psobject]$InputObject)
    if ($null -eq $InputObject) { return Get-RacExplorerRow $Id }
    foreach ($key in @('id','aid','kind','component_id','aspace_uri','blob','source_url')) {
        if ($null -eq $InputObject.PSObject.Properties[$key]) { throw "Expected a complete catalogue result with $key; use -Id for explicit snapshot-local IDs." }
    }
    $r=Get-RacExplorerRow ([long]$InputObject.id)
    foreach ($key in @('id','aid','kind','component_id','aspace_uri','blob')) {
        if ($r.$key -cne $InputObject.$key) { throw "Catalogue identity mismatch ($key); connect to the original snapshot." }
    }
    $expected="https://github.com/RockefellerArchiveCenter/data/blob/$($script:RacMeta.source_commit)/ead/$($r.aid)"
    if ($InputObject.source_url -cne $expected) { throw 'Catalogue source mismatch; connect to the original snapshot.' }
    $r
}
function Get-RacSelectionEntry {
    param($Row)
    [pscustomobject][ordered]@{
        id=$Row.id; aid=$Row.aid; kind=$Row.kind; component_id=$Row.component_id; aspace_uri=$Row.aspace_uri
        blob=$Row.blob; source_url="https://github.com/RockefellerArchiveCenter/data/blob/$($script:RacMeta.source_commit)/ead/$($Row.aid)"
        title=$Row.title; date_text=$Row.date_text; signature=$Row.signature
    }
}
function Assert-RacResearchPath {
    param([string]$Path)
    # Reject normal repositories and linked worktrees, including a not-yet-created subdirectory.
    $directory=[IO.DirectoryInfo]::new([IO.Path]::GetDirectoryName($Path))
    while ($null -ne $directory) {
        if (Test-Path -LiteralPath (Join-Path $directory.FullName '.git')) { throw 'Research selections must be stored outside Git working trees.' }
        if ($directory.Exists -and ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Research selection paths must not traverse symlinks or junctions.' }
        $directory=$directory.Parent
    }
}
