function Initialize-RacProvider {
    param([string]$Path)
    if (-not $Path) {
        $arch = [System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString().ToLowerInvariant()
        $rid = if ($IsWindows) { "win-$arch" } elseif ($IsLinux) { "linux-$arch" } else { throw 'Unsupported OS' }
        $Path = Join-Path $HOME ".rac-research-toolkit/provider/10.0.16-$rid"
    }
    $Path = (Get-Item -LiteralPath $Path -ErrorAction Stop).FullName
    # A provider is process-global. Refuse a different pre-loaded provider rather than silently mixing versions.
    if ('RacSqliteNativeLoader' -as [type]) {
        if ([RacSqliteNativeLoader]::ProviderPath -cne $Path -or -not [RacSqliteNativeLoader]::Ready) { throw 'Provider already loaded or initialization failed; start a fresh pwsh process.' }
        return
    }
    foreach ($name in @('Microsoft.Data.Sqlite.SqliteConnection','SQLitePCL.raw','SQLitePCL.SQLite3Provider_e_sqlite3')) {
        if ($name -as [type]) { throw 'A SQLite provider is already loaded. Start a fresh pwsh process.' }
    }
    $native = if ($IsWindows) { 'e_sqlite3.dll' } else { 'libe_sqlite3.so' }
    foreach ($name in @('SQLitePCLRaw.core.dll','SQLitePCLRaw.provider.e_sqlite3.dll','Microsoft.Data.Sqlite.dll',$native)) {
        if (-not (Test-Path -LiteralPath (Join-Path $Path $name) -PathType Leaf)) { throw "Provider incomplete: $name" }
    }
    Add-Type -TypeDefinition @'
using System;
using System.Reflection;
using System.Runtime.InteropServices;
public static class RacSqliteNativeLoader {
    public static string ProviderPath { get; private set; }
    public static bool Ready { get; set; }
    private static IntPtr handle;
    public static void Initialize(string path, string native, Assembly assembly) {
        ProviderPath = path;
        handle = NativeLibrary.Load(native);
        NativeLibrary.SetDllImportResolver(assembly, (name, a, flags) => name == "e_sqlite3" ? handle : IntPtr.Zero);
    }
}
'@ -ErrorAction Stop
    Add-Type -Path (Join-Path $Path 'SQLitePCLRaw.core.dll') -ErrorAction Stop
    Add-Type -Path (Join-Path $Path 'SQLitePCLRaw.provider.e_sqlite3.dll') -ErrorAction Stop
    [RacSqliteNativeLoader]::Initialize($Path,(Join-Path $Path $native),[SQLitePCL.SQLite3Provider_e_sqlite3].Assembly)
    [SQLitePCL.raw]::SetProvider([SQLitePCL.SQLite3Provider_e_sqlite3]::new())
    [SQLitePCL.raw]::FreezeProvider($true)
    Add-Type -Path (Join-Path $Path 'Microsoft.Data.Sqlite.dll') -ErrorAction Stop
    [RacSqliteNativeLoader]::Ready = $true
}
function Invoke-RacSql {
    param([Parameter(Mandatory)][string]$Sql,[System.Collections.IDictionary]$Parameters = @{})
    $ErrorActionPreference = 'Stop'
    if (-not $script:RacConnection) { throw 'Connect-RacCatalogue first.' }
    $cmd = $script:RacConnection.CreateCommand()
    try {
        $cmd.CommandText = $Sql
        foreach ($key in $Parameters.Keys) {
            $value = $Parameters[$key]
            if ($null -eq $value) { $value = [DBNull]::Value }
            $null = $cmd.Parameters.AddWithValue("@$key",$value)
        }
        $reader = $cmd.ExecuteReader()
        try {
            while ($reader.Read()) {
                $row = [ordered]@{}
                for ($i=0; $i -lt $reader.FieldCount; $i++) {
                    $row[$reader.GetName($i)] = if ($reader.IsDBNull($i)) { $null } else { $reader.GetValue($i) }
                }
                [pscustomobject]$row
            }
        } finally { $reader.Dispose() }
    } finally { $cmd.Dispose() }
}
function Convert-RacAid { param([string]$Aid) if ($Aid.EndsWith('.xml',[StringComparison]::Ordinal)) { $Aid } else { "$Aid.xml" } }
function Expand-RacRow {
    param([Parameter(Mandatory)]$Row)
    $Row.raw_fields = ConvertFrom-RacJson $Row.raw_fields
    $Row.dimes_links = (ConvertFrom-RacJson $Row.dimes_links)
    $digital = @(Invoke-RacSql 'SELECT digital_id,path,blob FROM digital_objects WHERE node_id=@id ORDER BY path' @{id=$Row.id})
    $containers = @(Invoke-RacSql 'SELECT type,value,source_id FROM containers WHERE node_id=@id ORDER BY type,value' @{id=$Row.id})
    $parents = [System.Collections.Generic.List[object]]::new()
    $seen = [System.Collections.Generic.HashSet[long]]::new()
    $parent = $Row.parent_id
    while ($null -ne $parent) {
        if (-not $seen.Add([long]$parent)) { throw 'Cycle in catalogue hierarchy' }
        $p = Invoke-RacSql 'SELECT id,parent_id,title,level,component_id,aspace_uri,access_notes,use_notes,raw_fields FROM nodes WHERE id=@id' @{id=$parent}
        if ($null -eq $p) { throw 'Missing ancestor' }
        $raw = ConvertFrom-RacJson $p.raw_fields
        $p.PSObject.Properties.Remove('raw_fields')
        $p | Add-Member -NotePropertyName unitids -NotePropertyValue @($raw.ids)
        $p | Add-Member -NotePropertyName containers -NotePropertyValue @($raw.containers)
        $p | Add-Member -NotePropertyName dates -NotePropertyValue @($raw.dates)
        $parents.Add($p)
        $parent = $p.parent_id
    }
    $parents.Reverse()
    $Row | Add-Member -NotePropertyMembers @{
        digital_objects = $digital; effective_containers = $containers; ancestor_context = $parents.ToArray()
        source_url = "https://github.com/RockefellerArchiveCenter/data/blob/$($script:RacMeta.source_commit)/ead/$($Row.aid)"
        online_status = 'not_verified'; mets_evidence = $(if ($digital.Count) { 'exact_export_link' } else { 'no_exact_export_link' })
    }
    $Row
}

function Get-RacWords {
    param([string]$Text)
    $word = [System.Text.StringBuilder]::new()
    for ($i=0; $i -lt $Text.Length;) {
        $category = [System.Globalization.CharUnicodeInfo]::GetUnicodeCategory($Text,$i).ToString()
        $width = if ([char]::IsHighSurrogate($Text[$i]) -and $i+1 -lt $Text.Length -and [char]::IsLowSurrogate($Text[$i+1])) { 2 } else { 1 }
        if ($category.EndsWith('Letter') -or $category.EndsWith('Number')) { $null = $word.Append($Text,$i,$width) }
        elseif ($word.Length) { $word.ToString(); $null = $word.Clear() }
        $i += $width
    }
    if ($word.Length) { $word.ToString() }
}
function ConvertFrom-RacJsonElement {
    param([System.Text.Json.JsonElement]$Element)
    switch ($Element.ValueKind.ToString()) {
        Object {
            $map = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
            foreach ($p in $Element.EnumerateObject()) { $map.Add($p.Name,(ConvertFrom-RacJsonElement $p.Value)) }
            return ,$map
        }
        Array {
            $items = [System.Collections.Generic.List[object]]::new()
            foreach ($item in $Element.EnumerateArray()) { $items.Add((ConvertFrom-RacJsonElement $item)) }
            return ,($items.ToArray())
        }
        String { return $Element.GetString() }
        True { return $true }
        False { return $false }
        Null { return $null }
        Number { $n = 0L; if ($Element.TryGetInt64([ref]$n)) { return $n }; return $Element.GetDouble() }
        default { throw 'Unexpected JSON value' }
    }
}
function ConvertFrom-RacJson {
    param([string]$Json)
    # Preserve ISO dates as strings and preserve empty/singleton arrays, also on PS 7.4.
    $doc = [System.Text.Json.JsonDocument]::Parse($Json,[System.Text.Json.JsonDocumentOptions]::new())
    try { return ,(ConvertFrom-RacJsonElement $doc.RootElement) } finally { $doc.Dispose() }
}
