# RAC Research Toolkit roadmap

Status as of 2026-12-18; independent research project.

| Version / module | Status |
|---|---|
| v0.1.0–0.1.1 monitor, API compatibility | Validated |
| v0.2.0 extended statistics | Validated |
| v0.2.1 global monitor and RF hierarchy | Productive manual integration run; 23,902 online records numerically reconciled (23,899 objects, 3 collections) |
| Global change detection and schedule | Implemented; follow-up production comparison and first scheduled run pending |
| v0.2.2 parallel probe | Serial and two-worker small live test passed; actual HTTP overlap not observed; allowed higher rates unknown |
| v0.2.2a visual reports | Validated: 20 SVGs across three automated reports; publication successful |
| v0.2.2b batch metadata | Seven-request live preview passed; Colton pagination and file links validated; Children online filter not reliable in RG 12 test |
| v0.2.2c digital assets | Colton HEAD preview received HTTP 403 twice; stopped; manifest GET not yet tested; diagnostics validated; persistent incremental cache planned |
| v0.2.2d METS metadata discovery | Validated: all 23,106 METS files processed in bulk; 2,837 with PREMIS size metadata |
| v0.2.2e EAD/METS crosswalk | Validated: 23,083 exact METS/EAD associations to 22,809 distinct components; DIMES identity remains separate |
| v0.2.2f bulk metadata analysis and cache | Full GitHub integration validated at pinned commit: 1,250 EAD finding aids (two documented repairs), 682,394 components, 654,702 file/item components, 23,106 METS objects. Automatic incremental transfer pending |
| v0.2.3 catalogue statistics | Validated: 683,644 searchable rows, including 682,394 components and 1,250 resources; pinned SQLite/FTS5 index, source commit, report and SVG. Automated incremental indexing pending |
| v0.2.3a data repository / release publishing | Validated: immutable catalogue-2026-12-18-v1, independent Windows/Linux release checks and Python signature comparison |
| v0.2.3b native PowerShell catalogue module | Validated: eight native cmdlets, Microsoft.Data.Sqlite, read-only and parameterized SQL under Windows and Ubuntu |
| v0.2.3c cross-repository integration | Validated: 9 Pester + 8 cross-language cases on each of Windows and Ubuntu (34 total); exact JSON equality |
| v0.2.3d automatic catalogue updates | Validated: Windows and Ubuntu external install/update tests (run 50326658570); prebuilt x64 provider, immutable releases, verified reuse, no SDK/Python invocation in consumer tests. Switching between two actual catalogue releases still pending |
| v0.3.0a Archive Explorer – local PowerShell | Validated: 42/42 Pester cases on Windows and Ubuntu (run 50334708846); 18 cmdlets; user confirmed local module reload and navigation |
| v0.3.0b Archive Explorer – browser | Validated: Chromium full 1.22 GB catalogue, Firefox and macOS 26 ARM64 WebKit fixtures, Pages deployed; Edge user confirms local SQLite import and search. Linux WebKit storage API absent; cross-origin release fetch failed in Pages probes. Full Firefox/macOS and native Safari untested |
| v0.3.0c Browser Catalogue Manager | Validated: runs 50358435648 and 50360398141, full SHA-256 after restart; published in run 50362493303; public mirror Range GET succeeds, cross-origin release CORS blocked. User confirmed existing OPFS migration and complete automatic installation in Chrome. Historical switching validated with synthetic databases; real second release pending. |
| v0.3.0d Browser Explorer | Preview: interactive local table, detail and hierarchy navigation, local JSON/CSV exchange compatible with PowerShell selection v1, optional public installation E2E. Native browser and cross-client runtime checks pending. |
| v0.3.0e PWA | Planned: offline shell and exportable research lists |
| v0.3.0f Three-client verification | Planned: full result parity and browser compatibility monitoring |
| v0.4.0 Citation Resolver | Planned: local book citation extraction, online/offline archival matches |
| v0.4.1 Digitization Request Assistant | Planned: identify non-online archival units, verify access and signatures, prepare and prioritize requests locally; manual RACcess submission, no automatic ordering |
| v0.5.0 Historical Source Discovery | Planned: contextual source retrieval, local text extraction and verification |
| v0.6.0 research knowledge graph | Long-term possibility |

See `docs/visual-reporting.md`, `docs/batch-metadata-preview.md` and `docs/digital-asset-inventory-preview.md`, `docs/mets-metadata-preview.md`, and `docs/ead-mets-crosswalk-preview.md`. Full PDF contents and personal research books are not committed by default. Published SVG assets use dated immutable paths and checksums for reproducibility and external citation. The monitor continues to store raw metadata and dated reports. No bypassing access limits; prefer caching and low-load bulk metadata alternatives.

See `docs/bulk-metadata-preview.md`. Personal digitization lists, request history, unpublished book excerpts and private PDFs remain local. Online status is not proof of digitization or access eligibility.

See `docs/catalogue-statistics-preview.md` for the index workflow and local search. No live online status is inferred from a missing METS association.

## Development and working conventions

- PowerShell-first for local research; PowerShell 7.x (currently supported release; module minimum 7.4), no targeted Windows PowerShell 5.1 support. Native result objects, pipeline support, Get-Help and explicit read/write boundaries.
- Python for bulk processing, testing and alternative CLI; no mandatory local Python dependency for basic PowerShell research.
- One shared SQLite/FTS5 schema, SQL query rules and scientific evidence semantics. JSON, CSV and XML for exchange. Pester and Python unittest; cross-language comparisons under Windows and Linux.
- Code in `newyear2006/rac-research-toolkit`; versioned public data and independent integration tests in `newyear2006/rac-research-data`. Release assets, not database Git commits. Never replace historical immutable assets.
- Explicit full copyable URLs and PowerShell commands in instructions; clearly identify repository and working directory.
- Private books, extracts, queries, request lists and personally received scans remain local; no automatic RACcess submissions.

See `docs/powershell-catalogue-preview.md` for the native module. Data release: https://github.com/newyear2006/rac-research-data/releases/tag/catalogue-2026-12-18-v1

See `docs/catalogue-updates-preview.md`: retain historical database versions, cache verified downloads, activate only after validation, PowerShell-first, prebuilt provider via immutable release (SDK only on build runners). Actual multi-version switching and automated publication of new catalogues remain pending.

See `docs/archive-explorer-preview.md`: the local explorer is PowerShell-native and works with the existing schema-1 catalogue. Save research selections outside Git, pin the database SHA-256, do not infer availability from METS. Browser exploration is a separate stage; no private research data is published. The user confirmed the original pipeline to Out-GridView worked interactively on Windows.

See `docs/browser-technology-lab.md`. SQLite-WASM + OPFS is the agreed browser architecture; CORS is a measured capability, not a guarantee. Keep a manual file-import path and do not assume storage persistence. After native module updates disconnect, remove the old module and import with `-Force` (or start a fresh PowerShell session).

See `docs/browser-archive-explorer-preview.md`. Preserve the same OPFS directory and database identity across application updates. Default technical tests use small fixtures; full public installation is opt-in to conserve Pages bandwidth. Personal research lists are explicitly saved as local files, never committed. PWA offline launch remains a separate milestone.
