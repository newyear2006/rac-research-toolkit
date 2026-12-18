# RAC Browser Archive Explorer — v0.3.0d preview

## Scope and compatibility

This update is applied on top of the validated v0.3.0c catalogue manager plus its wait fix. It adds an interactive local UI, not another database or a new release. SQLite-WASM 3.54.1, the immutable schema-1 catalogue, the version registry, OPFS directory/lock/file names and verified markers are unchanged. Existing browser installations should reopen automatically on the same origin and profile; do not clear browser data. There is no service worker yet. Full offline application launch is v0.3.0e.

## Research workflow

1. Open https://newyear2006.github.io/rac-research-toolkit/ after publishing this preview; check the active version. Choose **Zur Recherche**.
2. Search with keywords, years, optional unknown dates, level, finding aid, box/folder and exact METS link filters. Search still uses the existing bound SQL/FTS5 query, with a limit of 1–1,000 component results. The fixed reference-signature button is unchanged.
3. Click a column heading to sort ascending/descending; use the local text filter on all displayed fields or one named field. Column visibility is configurable during the session. These operations only affect loaded rows, not all database matches; FTS ranking is the initial search order. Findbuch search returns resource roots by ID/title substring (at most 1,000; narrow the filter if necessary). Direct children are loaded in pages of 100 using the last local node ID. An ancestor button opens that ancestor's detail; **Benachbarte Archivalien** lists the parent's children, including the selected leaf. **Zur letzten Suche** returns to the last search result.
4. Open a row for descriptions, controlled terms, own and ancestor access/use notes, containers, XML status, archival identifiers, original EAD source and exact METS metadata links. These are catalogue fields, not document contents. A missing METS link is not evidence that the object is undigitized or unavailable online. Live availability is not checked. Opening a source link explicitly navigates to GitHub; local database queries generate no RAC requests.
5. Select rows across searches and hierarchy views of the same active database; visible rows can be selected in bulk. The selection is in memory only. Save a JSON file before leaving the page or switching catalogue versions. The browser's Downloads handling controls the destination; keep personal files outside Git. CSV exports the current filtered/sorted rows (all defined export columns), not the full catalogue or the selection from other views. CSV is UTF-8 with BOM, comma-delimited, quoted and spreadsheet-formula-protected; JSON is the lossless selection exchange format.

## PowerShell exchange

The JSON envelope and identity fields follow `Export-RacResearchSelection` / `Import-RacResearchSelection` version 1 (schema string, source commit, database SHA-256, UTC timestamp, label, entries with snapshot-local id, aid, kind, component_id, aspace_uri, blob and source_url, plus title/date/signature). The browser re-resolves all identities before importing any rows and uses the original database contents rather than supplied titles. It recomputes the complete database hash directly from OPFS before both import and export. Files are limited to 10 MiB and 10,000 entries. The database must already be open at the original version; import does not switch versions or download anything. The browser never automatically sends lists or queries to a server. An ordinary local list is not encryption or backup.

Example after downloading a browser list locally (adjust filename):

```powershell
Set-Location C:\temp\rac-research-toolkit
Import-Module .\RacResearchToolkit\RacResearchToolkit.psd1 -Force
Connect-RacCatalogue
Import-RacResearchSelection "$HOME\Downloads\rac-research-<timestamp>.json" | Out-GridView
```

The inverse direction uses `Export-RacResearchSelection`, then selects the JSON file in the browser. The matching format has been checked against the PowerShell implementation; actual cross-client runtime exchange still needs a dedicated test.

## Automated workflows

See [WORKFLOWS.md](../WORKFLOWS.md) for all workflows. No manual Boolean inputs remain for browser testing or deployment.

| Workflow | Purpose |
|---|---|
| [CI – Browser Integration Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml) | Automatic on relevant code changes or manual; builds, unit tests and small actual-schema fixtures. |
| [CI – Full Catalogue Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-full-catalogue.yml) | Manual; tests the full catalogue, no deployment. |
| [CD – Deploy Production](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-deploy-production.yml) | Manual from main; same-commit build and full catalogue checks, verified mirror, public deployment and lightweight live CORS probe. |
| [CI – Public Installation Test](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-public-installation.yml) | Manual from main; tests the actual published commit, using a fresh runner profile. |

UI tests cover details, ancestor and sibling navigation, filtering/sorting, selection round-trip, spreadsheet export, invalid identity rejection and finding aid browsing. Chromium and Firefox are required; Linux and macOS WebKit remain diagnostic in ordinary integration runs. The full Chromium test additionally exercises reference hierarchy and METS. The standalone public E2E test checks the deployed manifest and build, installs the real public ZIP via the automatic route, checks size/hash/count/FTS5, executes the reference search, closes/restarts the profile, verifies zero catalogue download requests on restart, and recomputes SHA-256. It costs one additional catalogue download (212.41 MB of ZIP payload if successful; probes, retries, HTTP overhead not included). It leaves local user profiles untouched. Evidence is in `public-installation/` within the `rac-browser-public-installation-…` artifact.

No new release approval or data-repository change is needed. The production workflow retains the mirror and uses the existing Pages environment. The original application preview was locally checked with the actual prior built vendor libraries, Node tests and SQL fixtures. The container's local Chromium navigation was blocked by administrator policy; real browser, Pages and cross-client runtime validation must take place on the runners. The workflow refactor does not change application code or OPFS names.
