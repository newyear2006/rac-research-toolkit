# Native PowerShell catalogue module (v0.2.3b preview)

PowerShell-first, Python remains supported. The module reads the **same schema-1 SQLite index** as `scripts/search_catalogue.py`. No Python subprocess, network access, query logging, implicit package download or database write in the module. The GitHub data-repository test prepares a separate consumer environment.

## Requirements and explicit provider installation

- PowerShell 7.4 or newer (use a currently supported 7.x release), Windows or Linux x64/arm64; only Windows/Linux x64 CI is planned for this preview. Windows PowerShell 5.1 is not supported.
- .NET 10 SDK for the one-time provider build; not Python. Check `dotnet --list-sdks`. No separate .NET SDK needed for subsequent queries once the provider is prepared; PowerShell hosts its own .NET runtime. The provider binaries are not included in this source patch.
- A trusted local copy of `catalogue.sqlite` from the immutable release. The provider loads pinned Microsoft.Data.Sqlite.Core 10.0.16 and SQLitePCLRaw 2.1.14 (core, native provider and platform library) via NuGet; a high/critical NuGet advisory or downgrade fails the build. No claim of full dependency locking or security audit. Restart pwsh if a conflicting provider was already loaded. Provider binaries are installed outside the Git repository by default.

From the toolkit root:

```powershell
& ./tools/sqlite-provider/Install-RacSqliteProvider.ps1
Import-Module ./RacResearchToolkit/RacResearchToolkit.psd1
Connect-RacCatalogue -Path 'C:\temp\rac-catalogue\catalogue.sqlite'
```

The install script refuses to overwrite a provider directory; reuse an existing installation or specify a new `-Destination` and pass `-ProviderPath` to Connect. For Linux adjust the database path. No SDK download/install is automatic. A future release can supply verified prebuilt provider packages, with dependency notices.

Data release: https://github.com/newyear2006/rac-research-data/releases/tag/catalogue-2026-12-18-v1

Direct download: https://github.com/newyear2006/rac-research-data/releases/download/catalogue-2026-12-18-v1/catalogue.sqlite.zip

Pinned database SHA-256: `9cb902b64b99642937a8a045ef7a4ede6ce36f427add8a036c69f1660fdf5954` (uncompressed), ZIP SHA-256: `1a129f7a0dcb130221cfb16ce6eed19d1faf67e35ea22e7fafed015d452b13e9`. Verify before connecting. Connect validates schema/status/source commit and the FTS table, not a full integrity scan/hash; the independent release workflow performs full integrity checks. A local database or provider chosen by the user must be trusted.

## Queries

```powershell
Get-RacCatalogueInfo
Get-RacCatalogueStatistics
Search-RacCatalogue 'Nelson Rockefeller' -YearFrom 1947 -YearTo 1947 -Limit 30 |
    Select-Object title, aid, date_text, signature, mets_evidence
Search-RacCatalogue 'Sam Murray' -Phrase -Limit 50
$r = Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197
$r | Get-RacArchivalObject
$r | Get-RacDigitalObject
Get-RacFindingAid FA057
Get-RacArchivalObject -AspaceUri '/repositories/2/archival_objects/66306'
Search-RacCatalogue 'Nelson Rockefeller' -Mets Unlinked -Limit 50 |
    Select-Object title, signature, source_url | Export-Csv research-results.csv -NoTypeInformation -Encoding utf8
Disconnect-RacCatalogue
```

Use `Get-Help Search-RacCatalogue -Examples`. Result objects use Python-compatible snake_case names and preserve raw fields, ancestor context, inherited containers, access notes, source URL and METS evidence. Local integer `id` is **snapshot-local**, not a permanent archive identity. Use source commit plus finding aid/component ID or ArchivesSpace URI to cite. Do not mix row IDs across versions. Unknown or absent METS links do not establish lack of digitization or permission to access. Current online status always `not_verified`. FTS searches archival descriptions only, not primary-source PDF text. The year filter uses closed overlapping normalized year ranges; no inference for unknown dates unless `-IncludeUnknownDates` is explicitly used. Literal tokens are AND-combined, `-Phrase` requires adjacency. Limit is a cap (1–1000), not a total match count. Results are ordered as in Python; rank scores may differ slightly by SQLite version. No automatic update, local request submission, or browser explorer yet.

## External tests

In the separate `rac-research-data` repository run **RAC Verify Native PowerShell Client (preview)**: https://github.com/newyear2006/rac-research-data/actions/workflows/verify-powershell-client.yml

Input `toolkit_ref` must be a full trusted commit SHA of the installed toolkit patch (`git rev-parse HEAD`). No secret required. It checks out that exact code, downloads the pinned immutable release, validates both hashes, prepares the provider, copies the module to a separate module directory, imports by module name, runs nine Pester tests and eight complete JSON comparisons with the existing Python CLI. The comparison tolerates only small floating BM25 score differences, not row ordering or changed fields. A final SHA-256 test checks that queries did not modify the database. Test output contains public archive metadata only. GitHub Actions downloads the fixed data release once per OS. This is a manual preview, not part of the production monitor or a published module package.

Local authoring environment lacked PowerShell/.NET and network access to NuGet, so no native execution is claimed until these runner tests succeed.
