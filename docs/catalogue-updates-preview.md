# Catalogue updates and prebuilt SQLite provider (v0.2.3d preview)

PowerShell 7.4+ module (7.6.11 was the previously tested runtime). Windows x64 and Linux x64 are the prebuilt targets. ARM64 and macOS binaries are not included. No Python or .NET SDK is required for consumer operations; the provider is built with the pinned NuGet packages on GitHub runners. The existing SDK installer remains an alternative. The PowerShell module is loaded from the toolkit checkout; module-package distribution is a separate task.

## Maintainer: build and publish the provider

Enable release immutability in the toolkit repository (not just the data repository):

https://github.com/newyear2006/rac-research-toolkit/settings

Run https://github.com/newyear2006/rac-research-toolkit/actions/workflows/prepare-sqlite-provider-release.yml on `main`. Two x64 distributions are built, extracted, and smoke-tested with FTS5 before a draft is created. The workflow never overwrites an existing tag/release. Before publishing, review the original NuGet licensing metadata and license/notice files included in each ZIP. Ensure any license text or attribution required by the packages but absent from the archives is added through a reviewed new package build (do not publish incomplete notices). The ZIPs contain runtime DLLs/native libraries and notices, not a local SDK. Only publish when the build and license review are satisfactory. The draft is at https://github.com/newyear2006/rac-research-toolkit/releases . The expected tag is `sqlite-provider-10.0.16-r1`.

## Consumer

```powershell
Set-Location C:\temp\rac-research-toolkit
Import-Module .\RacResearchToolkit\RacResearchToolkit.psd1
Install-RacCatalogueProvider
Update-RacCatalogue
Connect-RacCatalogue
Search-RacCatalogue 'Nelson Rockefeller' -YearFrom 1947 -YearTo 1947 -Limit 100
Disconnect-RacCatalogue
```

If a provider was already installed by the SDK-based installer, reuse it and omit `Install-RacCatalogueProvider`, or install the prebuilt provider with `-Destination` into a fresh directory, passing `-ProviderPath` to Update/Test/Connect. The prebuilt installer refuses to overwrite an existing provider, including a manual install without matching manifest. A provider loaded in a PowerShell process cannot be switched; use a fresh process. For other local database paths, `Connect-RacCatalogue -Path ...` still works. `-Root` changes the catalogue root, not the default provider path.

```powershell
Get-RacCatalogueRelease | Select-Object tag_name, published_at
Get-RacLocalCatalogue
Update-RacCatalogue -Version catalogue-2026-12-18-v1 -NoActivate
Update-RacCatalogue -Version catalogue-2026-12-18-v1
Test-RacCatalogue -Full
Connect-RacCatalogue
```

`Update-RacCatalogue` selects the latest immutable non-prerelease catalogue by the date and numeric revision in its tag, not by GitHub's general latest release pointer. If the newest release has an unsupported schema the operation fails rather than silently falling back. Explicit version selection is recommended for citations. `-NoActivate` installs without changing the active marker. Switching versions requires a subsequent Connect; an already-open connection remains on its original database. `-WhatIf` performs no update. Installed releases remain under `$HOME/.rac-research-toolkit/catalogues/<tag>/`; the small `active-catalogue.txt` marker is replaced only after validation. Provider files remain under `provider/10.0.16-<rid>`. No deletion or overwrite of existing version directories. On corrupt cached bytes, stop and investigate or move the damaged directory aside manually; do not silently replace it. Temporary ZIP plus extracted DB require sufficient disk space (first catalogue ~1.43 GB plus overhead; each historical DB ~1.22 GB). Repeated Update still requests small public release metadata and the manifest; no database ZIP download if cached bytes verify. No automatic scheduled updates yet.

## Trust and tests

The public GitHub release API must expose `immutable=true` and SHA-256 asset digests. The installer refuses missing digests, unexpected URLs, size/hash mismatches or inconsistent manifests, without fallback. Downloads are restricted to the named project repositories and version tags; the GitHub CDN redirect is handled by PowerShell. ZIP entries must be exact flat allowlisted filenames with matching length and hash. New catalogues are validated read-only with `integrity_check`, foreign key check, expected row count, source metadata and an FTS5 query before activation. Cached catalogues use `quick_check` with the same hash and other checks. Full FTS external-content integrity is not repeated by the read-only local check; the immutable release was independently tested using a working copy. `Test-RacCatalogue` is offline and checks against the locally saved manifest; it does not independently authenticate that manifest. Use Update for a fresh comparison with the immutable release. Release hashes are integrity checks rooted in trust in GitHub and the project publisher, not a separate signature verification. `Connect` opens a local file without networking or a full hash scan; use Test for explicit revalidation. Never store personal research material in a public release.

The external data repo workflow exercises actual public downloads on Windows/Linux, first installation, cache reuse, `-WhatIf`, `-NoActivate`, tampered manifest rejection, local validation and the known signature. It makes no SDK/Python invocation in the consumer code path, though hosted runners may have both preinstalled. Only one actual catalogue release is currently available; real switching between two historical releases is pending. Packaging fixture tests do not establish native provider functionality. No new RAC service requests.

## Provider license review correction

The first build artifacts contained NuGet `.nuspec` metadata but no full license texts. Do not publish that draft. Delete only the unpublished `sqlite-provider-10.0.16-r1` draft via GitHub Releases (never delete a published or immutable release or an existing tag). Then run the corrected workflow. If a tag already exists, stop; the workflow deliberately does not overwrite tags.

The corrected workflow downloads full MIT and Apache 2.0 texts and upstream NOTICE files and records exact source commits, source URLs and SHA-256 digests in `notice-upstream-provenance.json`. Microsoft source is pinned to the commit in the actual NuGet metadata. For SQLitePCLRaw the exact version tag is preferred when resolvable; otherwise v2.1.11 and current main (resolved to a commit) are explicitly identified as supplemental upstream references, not proof of the 2.1.14 binary's source commit. The resulting documents must be reviewed before publishing. Both OS builds must agree on every notice digest. If retrieval fails or notices are missing, no draft is created.

No runtime package versions or client download paths change. Re-run the independent data-repository workflow only after the corrected draft is reviewed and published, using the new toolkit commit SHA.
