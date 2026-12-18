# RAC Catalogue Statistics (v0.2.3 preview)

## Scope and reproducibility

This standalone manual workflow reuses the already validated v0.2.2f reviewed-repairs parser and pinned sparse Git acquisition. Install on top of that patch; it also imports the v0.2.2d METS parser and v0.2.2e crosswalk parser. No calls to RAC API/IIIF or asset downloads; no private data inputs, no commits, no changes to monthly monitoring. The sole source is the public GitHub export at `70e53b6748e7b206585fa25be6c5be265ff9cb5d` (2026-12-01), not a latest catalogue. The full baseline is checked against the prior validated run 50296314656. Every source XML is verified against its Git blob and the aggregate bytes/counts. Any unexpected parsing/integrity error fails the build; the incomplete DB is not uploaded. The reviewed repair rules and header exceptions are inherited unchanged. Original/derived repair bytes and exact changes are retained in the report artifact.

Expected baseline: 1,250 resources (two repaired), 682,394 components (654,702 file/item), 23,106 METS rows, 23,083 exact METS associations to 22,809 unique components. The DB has an additional separate resource row per finding aid (683,644 node rows expected). These are description units, not counts of physical documents or digitization rates.

## Index and search

SQLite database includes:
- `findings`: path identifier, source Git blob, original/parsed SHA-256, raw EAD header, header and XML processing status.
- `nodes`: resource and component rows, parent row, component ID, title, ancestor titles, own dates and normalized year bounds, descriptions/controlled terms, own access/use notes, own IDs and container fields, exact source links when explicitly present. `raw_fields` is structured extracted metadata, not raw XML. Internal integer row IDs are snapshot-local. Cite the source commit, finding aid and component/ArchivesSpace identifier instead.
- `containers`: nearest explicit values by container type, and source row. Box and folder filters are exact value tests, not a reconstruction of every nested container relationship; inspect original container parent IDs and ancestors before ordering. Multiple boxes/folders can appear in the same record; co-occurrence is not proof of a particular pair.
- `digital_objects`: local METS ID, original and normalized finding aid reference, component ID, exact/ambiguous/missing status, unique EAD link only for exact matches. Absence of an exact link is not evidence that an item is undigitized or unavailable. No live DIMES availability or access decision is asserted; explicit EAD DIMES URLs are stored separately and not tested.
- `catalogue_fts`: SQLite FTS5 external-content index over title, ancestor titles, own selected descriptive notes, terms, signature, date text. The index is checked against content with FTS5 integrity-check rank=1; DB integrity and foreign keys are also checked. Searches are over metadata, not PDF contents. Ancestor descriptions and restrictions are not copied as if they were the component's own text; restrictions are returned as separate ancestor context. The selected EAD note fields are not an exhaustive XML full-text representation.

Date filters use the envelope of valid closed year intervals in the component's own `unitdate/@normal`; no inference from display date text or ancestors. Intervals overlap the requested year range; ambiguous/undated rows are excluded by default when filtering dates, or included with `--include-unknown-dates`. Month/day precision is not asserted. Multiple noncontiguous dates can produce false positive overlap because of the envelope. Full date strings and attributes are retained for review.

Run the workflow `RAC Catalogue Statistics (preview)` once. It uploads a small `rac-catalogue-report-*` (summary, inventory, finding aid counts, repairs, SHA-256, dated SVG, known-signature smoke test) and a separate, potentially large `rac-catalogue-index-*` (DB and database-manifest) only on success. Artifacts expire after 30 days; download for local preservation. Size and duration of the full new index are unmeasured. Use the report artifact for troubleshooting; do not upload the DB back to ChatGPT unless necessary. Do not commit the DB, private research or searches to the public repository. There is no automatic publication of the SVG yet: preserve the dated `assets/.../v1/` directory plus report/summary and source commit when publishing. For stable links use a commit permalink rather than a branch link. No historic output is overwritten by the builder (output directories must be new).

PowerShell, after extracting the index artifact outside the repo:

```powershell
Set-Location C:\temp\rac-research-toolkit
$db = 'C:\temp\rac-catalogue\catalogue.sqlite'
python scripts/search_catalogue.py --db $db --aid FA057 --box 13 --folder 197 --json
python scripts/search_catalogue.py --db $db 'Nelson Rockefeller' --year-from 1947 --year-to 1947 --limit 30
python scripts/search_catalogue.py --db $db 'Sam Murray' --phrase --include-unknown-dates --year-from 1947 --year-to 1947 --limit 30
python scripts/search_catalogue.py --db $db 'Nelson Rockefeller' --mets unlinked --limit 30 --json
```

The first command should locate Minutes, 1909–1914 (ArchivesSpace `/repositories/2/archival_objects/66306`). Other queries are examples, not predicted search results. Default search is all supplied word tokens (AND) across indexed fields; `--phrase` requires adjacency within an indexed field. The ranked limit is not a total count. `--include-resources` permits root rows. `--json` emits full structured evidence including ancestors, source URL, original container metadata, and METS IDs; no private query logs or network. `--mets unlinked` is an export-association filter only, not a list of undigitized objects. Check current DIMES, restrictions, and RAC request requirements manually before ordering. Python must include SQLite FTS5; standard modern Python distributions normally do, but local support needs testing. Verify the SHA-256 in `database-manifest.json` using `Get-FileHash $db -Algorithm SHA256`.

## Changes and next phase

`--previous-inventory <git-inventory.json>` on the builder produces added/changed/removed paths and unchanged count based on Git blob IDs. The preview intentionally stays pinned; this does not yet update to new RAC commits, reuse EAD parse rows across runs, or restore a cache from Actions. Those are subsequent integration tasks, as are automatic monthly publication, actual DIMES identifier reconciliation, Pages explorer, citation resolution and digitization request preparation. The public GitHub export and live DIMES have different scope and dates.
