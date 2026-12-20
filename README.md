# RAC Research Toolkit

**Discover archival sources. Understand their context. Build your own research collection.**

Independent research software for exploring the public metadata of the [Rockefeller Archive Center (RAC)](https://rockarch.org/). Not affiliated with or endorsed by RAC.

[**Open the Archive Explorer**](https://newyear2006.github.io/rac-research-toolkit/) · [Latest monitor report](reports/latest.md) · [Roadmap](ROADMAP.md) · [Documentation](docs/README.md) · [Data releases](https://github.com/newyear2006/rac-research-data/releases)

**Development status (19 December 2026):** v0.3.1a.1 visual explorer UX accepted after production deployment; v0.3.1b standalone archive browsing deployed and usable; v0.3.1b.1 dense-chart refinement deployed, maintainer reports improved Sunburst; v0.3.2a full date inventory validated; v0.3.2b full date model and FTS benchmark validated; schema-2 candidate and legacy three-client checks validated; v0.3.2c precise date search and schema-2 release deployed in run 50541797370; maintainer confirmed the existing V1 search and explicit V2 installation/search; v0.3.2d historical timeline deployed in run 50595508544; maintainer reports good basic appearance, minor UX review open; v0.3.3a global/direct search deployed in run 50602679802; v0.3.3b full-result research statistics validated and deployed in run 50606331221; v0.3.3c optional digital discovery deployed in run 50609577963; v0.3.3d visual weights, timeline drill-down and digital filter passed browser CI run 50611565784 (publication completion not independently checked); v0.3.3e shareable research links and explicit media-link resolution implemented ([Deep links and historical sources](docs/research-links.md), browser/native CI pending); v0.3.0f research-first interface and three-client compatibility validated; Pages deployment and the corrected public compatibility probe passed; monitor visual edition v4 published and all eight practical acceptance checks passed; the full public installation of the latest UX and controlled PWA update remain separate checks. [Evidence and remaining checks](docs/validation-2026-12-19.md).

**20 December follow-up:** maintainer confirms v0.3.3e.2 multi-tab use and PWA-to-browser deep links (some under one second; PWA/browser transition still takes 5–7 seconds). Formal CI evidence pending. v0.3.3f begins with a read-only [METS media inventory](docs/media-inventory.md); no live media checks or new catalogue release.

## What can I do today?

| | Research task | Available now |
|---|---|---|
| 🔎 | Discover | Search 683,644 archival descriptions, including 1,250 finding-aid roots, by person, topic, date, archive level or signature. |
| 📚 | Understand | Explore parent collections, related records, archival signatures, descriptive notes and METS associations. |
| 🔖 | Collect | Select records, save a local research list, export CSV or portable JSON and exchange selections across the three clients. |
| 📴 | Work offline | Install the browser app where supported; after initial catalogue and application setup, search without a network connection. |
| 📊 | Monitor | Consult dated measurements and reproducible SVG reports with native RF drill-down and links to live DIMES. |
| 🔗 | Trace sources | Retain exact archival identifiers, historical metadata versions and source references. |

The catalogue contains **metadata, not a full-text corpus of archival documents**. It represents a fixed historical export, not live access or digitization status. The current V2 download is about 207 MB; allow more than 1.31 GB of local storage plus temporary space (and 1.22 GB more if retaining V1). Browser storage varies by device. Personal lists stay local; export them for backup, and do not clear site data casually.

### Start researching

1. Open the [Archive Explorer](https://newyear2006.github.io/rac-research-toolkit/) in a normal browser profile, preferably Chrome or Edge for the first visit.
2. Install/open the catalogue and wait until it is ready. Search for a name, such as `Nelson Rockefeller`, or use the additional filters.
3. Open an archival record, browse its context and add relevant records to your selection. Explicitly save or export your list.
4. For offline use, wait for the offline application to be ready and optionally install it through your browser's app menu. Reopen using the same profile. Source websites and live availability checks require connectivity.

The v0.3.1a [visual explorer preview](docs/visual-archive-explorer.md) is validated in browser CI and deployed with the accepted UX correction v0.3.1a.1: paired Treemap/Sunburst views of loaded, filtered descriptions grouped by finding aid. The v0.3.1b preview adds an independent archive-root entry and on-demand EAD drill-down with subtree description counts; required browser CI is pending.

The v0.3.3a preview adds global/direct search scopes, count-only results and matching timeline filters on schema 2; see [Historical Date Explorer and metadata search](docs/historical-date-explorer.md). Legacy queries remain unchanged.

Technical diagnostics are available on demand; they are not the starting point for research. See [user and developer guides](docs/README.md) for PowerShell, Python and browser details.

## Where are we going?

| Next capabilities | Research benefit |
|---|---|
| 🎯 Visual Archive Explorer (v0.3.1b–c) | Extend the visual preview with on-demand archive hierarchy, drill-down and research actions. |
| 🧾 Citation Resolver (v0.4.0) | Match historical citations in books or notes to candidate archival records, with evidence and uncertainty. |
| 📄 Digitization Request Assistant (v0.4.1) | Verify signatures and access conditions, prioritize documents and prepare requests for manual submission. |
| 🔍 Historical Source Discovery (v0.5.0) | Discover and compare sources in locally available books and documents. |
| 🕸️ Research Knowledge Graph (v0.6.0) | Explore documented connections between people, institutions, events and sources. |

These are planned, not current features. The experience will follow the research tasks **discover → understand → collect → cite → request → connect**, with understandable feedback, progressive disclosure and accessible mobile/desktop layouts. [Research UX principles](docs/research-ux.md).

## For developers

| Layer | Technology |
|---|---|
| Shared catalogue | SQLite schema 1 and schema 2 (pinned, versioned releases), FTS5, pinned RAC EAD/METS public exports, SHA-256 verification |
| Browser/PWA | HTML, CSS, JavaScript modules, SQLite WASM 3.54.1, hash-wasm, dedicated worker, OPFS SAH-pool, Service Worker / Cache Storage |
| PowerShell | PowerShell 7.4+, Microsoft.Data.Sqlite, native pipeline objects, read-only catalogue; Windows/Linux x64 provider |
| Python | Python 3, standard-library SQLite for search, bulk processing and research-list exchange |
| Verification | GitHub Actions, Pester, Python unittest, Node tests, Playwright; three-client parity on identical database bytes |
| Distribution | GitHub Pages application, immutable catalogue/provider releases, separate software and data repositories |

The source tree uses `browser-lab/`, `RacResearchToolkit/`, `scripts/`, `tools/`, `tests/`, `docs/` and `.github/workflows/`. No server-side query service is required for local catalogue research. Build tools are not required for normal browser use. Browser compatibility is measured, not assumed: full Chromium and small Firefox offline tests passed; native Safari and mobile offline storage need separate validation.

### Workflow quick start

| Task | Workflow |
|---|---|
| Push relevant code changes | Automatic Browser Integration Tests |
| Repeat normal tests | [Browser Integration Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml) |
| Test the complete catalogue | [Full Catalogue Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-full-catalogue.yml) |
| Compare PowerShell, Python and browser | [Three-Client Integration Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/three-client-integration.yml) |
| Inventory explicit historical media addresses | [METS Media Inventory](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-media-inventory.yml) |
| Publish tested application (main) | [Deploy Production](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-deploy-production.yml) |
| Verify full public installation | [Public Installation Test](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-public-installation.yml) |
| Check live download paths only | [Browser and CORS Compatibility](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-compatibility-monitor.yml) |

These entry points require no manual parameters. [Complete workflow index and failure handling](WORKFLOWS.md).

## Scientific integrity and privacy

- [Current immutable catalogue](https://github.com/newyear2006/rac-research-data/releases/tag/catalogue-2026-12-18-v1): 682,394 components and 1,250 resource descriptions; 23,106 METS records, 23,083 exact associations, two documented XML repairs.
- [Upstream metadata](https://github.com/RockefellerArchiveCenter/data) is CC0; rights to underlying documents are separate. Missing METS associations do not prove lack of digitization or online access.
- Use documented sources, bounded requests and verified local caches. Stop on access denial; no bypass, scraping of restricted content or automatic archival ordering.
- Private books, extracts, queries, research lists and individually supplied scans must stay outside public repositories. Local browser storage is not encrypted by this app and is not a backup.
- [Dated reports](reports/) · [Latest visual report](reports/latest.md) · [Example: 18 December 2026](reports/2026/2026-12-18_090215328_UTC_RAC_Monitor.md) and [monitor methodology](docs/methodology.md) preserve earlier evidence. Historical instructions are retained in Git history, including the [original monitor README](https://github.com/newyear2006/rac-research-toolkit/blob/1c2857883f4361edffa5694037284203e15243c8/README.md).

Full-result statistics preview: `Search-RacCatalogue Kennedy -AllFields -IncludeResources -Statistics` (Python `--statistics`); PWA: open the statistics section after a successful search. See [field and METS count semantics](docs/historical-date-explorer.md).
