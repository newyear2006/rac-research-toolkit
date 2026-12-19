# RAC Explorer v0.3.0f — Research-first interface and three-client compatibility

## Research-first UX

The page starts with a concise catalogue/offline status and a search box. There are no preselected years or example query. Advanced filters (including resources), management, verification and all raw JSON are available but not opened by default. Once a catalogue is open, the installation button moves to catalogue management. Metadata titles and descriptions, signatures and access notes are presented as readable text. Technical source identities remain accessible in the detail view. The results grid remains horizontally scrollable, including on mobile; this is not a complete mobile/accessibility redesign. No changes to OPFS names, data schema, release URLs or local selection storage keys. Existing PWA lifecycle still requires closing all app windows for a waiting update. Missing METS does not imply a lack of digital access.

Ordinary CI includes Python selection unit tests, Python–WASM parity on identical synthetic database bytes, and browser UI tests of the default collapsed diagnostics and normal search. It does not download the full catalogue for every commit.

## Which workflow?

| Task | Workflow |
|---|---|
| Push changes | Automatic Browser Integration Tests |
| Repeat normal tests | [Browser Integration Tests](../.github/workflows/browser-technology-lab.yml) |
| Verify the real catalogue | [Full Catalogue Tests](../.github/workflows/browser-full-catalogue.yml) |
| Compare PowerShell, Python and browser on real catalogue | [Three-Client Integration Tests](../.github/workflows/three-client-integration.yml) |
| Publish tested application | [Deploy Production](../.github/workflows/browser-deploy-production.yml) |
| Verify public first installation and offline restart | [Public Installation Test](../.github/workflows/browser-public-installation.yml) |

Three-Client Integration Tests is manual, no parameters, no publication. It runs on Ubuntu 24.04 with the reviewed native provider, Python 3.12 and pinned Chromium/SQLite WASM. The manifest in the checked-out commit determines the immutable catalogue. Downloads the catalogue once via the existing PowerShell updater, passes the same verified file to all three clients. Browser uses the actual worker and OPFS with a temporary local origin and profile; the test harness is never deployed. Compares ranked result order and exact fields (not raw floating-point BM25 scores), source identity, reference hierarchy, containers and METS. Checks 6 directed list exchanges and rejects tampered identities in all clients. Only fixed public reference queries and selections; no personal history. Writes `three-client.json` with status, counts, result IDs, client runtime versions and catalogue hash. Full run [50459039057](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50459039057) passed on 2026-12-19: 11 search cases, six list exchanges, three tamper rejections, database unchanged. Scope and publication status: [validation record](validation-2026-12-19.md).

## Python research lists

`python scripts/research_selection.py --db <local-catalogue.sqlite> --export <private-list.json> --id 47733 --label "Reference"`

`python scripts/research_selection.py --db <local-catalogue.sqlite> --import <private-list.json>`

Use IDs obtained from the same catalogue. Optional `--json` on import for machine-readable output. Version 1 format, pinned source commit and SHA-256, full identity verification; imported display text is reconstructed from the database, not trusted from JSON. Export deduplicates IDs, refuses existing files, Git worktrees and symlink directories. Uses an exclusive same-filesystem hard link; filesystem must support hard links. Private lists remain outside repositories and are not encrypted. This tool is independent of the provider and browser. Do not edit the database while using any client.

## Next UX work

Observe actual research tasks (find a person, navigate a collection, save a shortlist, cite a source) on desktop and phone. Next improve result presentation, empty/error states, readable citation copy, selection review, accessibility and language choices. Preserve expert controls, never infer current availability from historical metadata. Do not change data format or PWA/OPFS compatibility solely for a visual redesign.
