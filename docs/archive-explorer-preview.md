# Local Archive Explorer (v0.3.0 preview1)

PowerShell 7.4+; existing Microsoft.Data.Sqlite provider and schema-1 catalogue. No rebuild or new RAC requests. This preview adds navigation and local research selections to the existing search pipeline; the public browser version is a separate stage. Existing monitoring and immutable releases are not changed.

## Start

Open a new PowerShell 7 session after updating the toolkit (to avoid retaining old module functions):

```powershell
Set-Location C:\temp\rac-research-toolkit
Import-Module .\RacResearchToolkit\RacResearchToolkit.psd1
Connect-RacCatalogue
```

If not already installed, run `Install-RacCatalogueProvider` and `Update-RacCatalogue` once. To open another local snapshot, use `Connect-RacCatalogue -Path ...`. For reproducibility, choose the named catalogue release:

https://github.com/newyear2006/rac-research-data/releases/tag/catalogue-2026-12-18-v1

## Navigate

```powershell
$r = Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197
$r | Get-RacCatalogueAncestor | Format-Table level,title,signature
$parent = $r | Get-RacCatalogueAncestor -Immediate
$parent | Get-RacCatalogueChild | Out-GridView
$parent | Get-RacCatalogueChild -CountOnly
```

`Get-RacCatalogueNode` accepts resources as well as components. Full pipeline objects are checked against the active catalogue (source URL, finding aid, Git blob, row ID, archival identifiers). An explicitly supplied `-Id` is snapshot-local; never reuse it across unverified snapshots. `Get-RacCatalogueAncestor` returns root-to-parent, excludes the selected node, returns nothing for a resource root. `Get-RacCatalogueChild` returns **direct** children only; no recursive expansion. Page size 1–1000 (default 100). `-AfterId` is a stable cursor within the same snapshot and parent; the count with `-CountOnly` is independent of page size but respects cursor and level filters. Results are expanded as native PowerShell objects; the base SQL page is buffered before enrichment queries. No network access or new database writes occur.

```powershell
$page = @($parent | Get-RacCatalogueChild -Limit 5)
if ($page.Count -gt 0) {
    $parent | Get-RacCatalogueChild -AfterId $page[-1].id -Limit 5
}
Get-RacFindingAid FA057 | Get-RacCatalogueChild | Out-GridView
```

The known FA057, box 13, folder 197 target has a direct parent called “Minutes and Reports” with 13 direct children (including the target) in the original EAD. Original source: https://github.com/RockefellerArchiveCenter/data/blob/70e53b6748e7b206585fa25be6c5be265ff9cb5d/ead/FA057.xml

## Save and reopen a research selection

```powershell
$selected = Search-RacCatalogue 'Nelson Rockefeller' -YearFrom 1947 -YearTo 1948 -Limit 100 |
    Out-GridView -PassThru
if ($selected) {
    $saved = $selected | Export-RacResearchSelection -Label 'Research 1947-1948'
    $saved
    Import-RacResearchSelection $saved.Path | Out-GridView
}
```

Default location `$HOME/.rac-research-toolkit/research/selection-<UTC>-<GUID>.json`. An explicit `-Path` is optional, must end in `.json`, and must be outside Git worktrees. Existing files are never overwritten; `-WhatIf` does not write or create directories. Export rejects Git ancestors and existing symlink/junction ancestors. Do not copy private research selections into a public repository or shared directory. The JSON is not encrypted. It contains selected identifiers, title/date/signature, optional label, exact source commit, schema, complete database SHA-256 and UTC creation time. No private books or historical PDF content is included. Export deduplicates selected nodes and limits file size to 10 MiB and selection size to 10,000 rows. Export/import hash the local database once; that requires a sequential read of the 1.22 GB file, not a network transfer.

Import checks the exact database SHA-256, source commit, schema and all selected identities before rehydrating any results. It does not activate or download a different version. The stored labels and titles are not used to resolve identities. The returned native objects can be piped into existing functions (e.g. `Get-RacDigitalObject`). Metadata and access notes do not prove present-day access eligibility; `no_exact_export_link` is not a claim that a record is undigitized.

## Tests

Independent workflow in the data repository: https://github.com/newyear2006/rac-research-data/actions/workflows/verify-archive-explorer.yml

Specify the full trusted toolkit commit. The workflow installs published provider/catalogue into a fresh consumer path, runs the nine original and twelve new Pester cases under Windows and Ubuntu, checks the final database hash. Native PowerShell and Pester execution pending. Local development checks: 10 existing Python tests; SQL queries extracted from the module tested on actual FA057 (250 components, target with 13 siblings including itself); module manifest/export lists and YAML checked. No full database or PowerShell runtime in authoring container. Out-GridView rendering is not exercised by CI.

## Next: browser explorer

The 1.22 GB SQLite file stays a release asset. Prototype a compact derived static metadata index partitioned into bounded chunks, with explicit snapshot provenance and measurable coverage. Explore browser-side search and hierarchy fetching without publishing research lists or requiring a full catalogue download. Treat any reduced index as partial; validate recall against the local full index. A live API mode is a separate option only if documented browser access and request constraints permit it. No browser code is included here.
