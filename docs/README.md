# Documentation — start here

Current guide as of 2026-12-20. [Current development checkpoint / new chat](development-handoff-2026-12-20.md). [Project overview](../README.md) · [Roadmap](../ROADMAP.md) · [Workflow index](../WORKFLOWS.md) · [Validation checkpoint](validation-2026-12-19.md)

## For researchers and maintainers

| Guide | Purpose / current status |
|---|---|
| [Development handoff](../AGENTS.md) | Repository context, update delivery and verification conventions |
| [Current development checkpoint](development-handoff-2026-12-20.md) | Start here for a new chat: verified state, source pins, pending work and collaboration rules |
| [Research-first UX](research-ux.md) | Current design principles for new features |
| [Browser PWA](browser-pwa-preview.md) | Current offline storage, install, update and selection behavior |
| [Three-client integration](three-client-integration.md) | Current search/list interoperability and Python selection commands |
| [Local archive explorer](archive-explorer-preview.md) | PowerShell search, hierarchy, selections; examples from v0.3.0a |
| [Catalogue updates](catalogue-updates-preview.md) | Provider and versioned native catalogue installation; release preparation is maintainer-only |
| [Native PowerShell](powershell-catalogue-preview.md) | Native module setup and query examples; earlier cmdlet subset |
| [Catalogue statistics](catalogue-statistics-preview.md) | SQLite schema and build/index provenance |
| [Browser explorer](browser-archive-explorer-preview.md) | Earlier UI and selection examples; current workflow names in the workflow index |
| [Measurement methodology](methodology.md) | Monitor semantics and request policy; distinct from the fixed metadata catalogue |
| [Visual Archive Explorer](visual-archive-explorer.md) | v0.3.1a loaded-row Treemap/Sunburst preview; CI pending |
| [Historical Date Explorer](historical-date-explorer.md) | Date inventory, precision semantics, planned date queries and timeline |
| [METS media inventory](media-inventory.md) | Pinned media addresses, provenance, coverage and access-policy boundaries |
| [Media identity preview](media-identity-preview.md) | Bounded public detail metadata experiment and evidence levels |
| [Media availability register preview](media-availability-register.md) | Offline exact catalogue join, manual media evidence and bulk coverage assessment |
| [Offline identity crosswalk](media-offline-crosswalk.md) | Deterministic RAC identity hypothesis, full offline reconciliation and reusable evidence boundaries |
| [Online discovery register candidate](online-discovery-register.md) | Catalogue-bound compact sidecar, evidence states and future activation contract |
| [Historical image Treemap candidate inventory](thumbnail-inventory.md) | Completed offline photographic evidence, IIIF preview and cache design, no live requests |
| [Offline IIIF inspector](iiif-manifest-inspector.html) | Optional local technical diagnostic; see the inventory guide for instructions |
| [Visual reporting](visual-reporting.md) | Dated immutable SVGs and reproducibility |
| [Action runtime maintenance](action-runtime-maintenance.md) | Reviewed runtime baseline, dependency upgrade rules |

## Historical technical records

These documents preserve how experiments were run and what was learned. Old installation commands, preview statuses and workflow inputs describe their historical stage; **do not use them as current release instructions**. Current operational instructions are in [WORKFLOWS.md](../WORKFLOWS.md). Historical reports and original XML repair evidence must not be rewritten as if newer measurements were observed at their original dates.

| Historical guide | Scope |
|---|---|
| [Browser technology lab](browser-technology-lab.md) | SQLite WASM/OPFS, CORS, WebKit and version-manager development |
| [Extended statistics](extended-statistics-preview.md) | API counts, date ranges |
| [Collection discovery](collection-discovery-preview.md) | Collection inventory |
| [Global online inventory](global-online-inventory-preview.md) | Global reconciliation |
| [Parallel probe](parallel-probe-preview.md) | Small bounded concurrency experiment |
| [Batch metadata](batch-metadata-preview.md) | Colton and pagination |
| [Digital asset inventory](digital-asset-inventory-preview.md) | Paused after 403; no direct access retry without review |
| [METS discovery](mets-metadata-preview.md) | Public export analysis |
| [EAD/METS crosswalk](ead-mets-crosswalk-preview.md) | Exact metadata associations |
| [Bulk metadata](bulk-metadata-preview.md) | Bulk extraction and documented XML repairs |

## Keep documentation current

For each functional change update the user-facing capabilities/limits in README, the affected roadmap row and its validation scope, and the relevant guide. For workflow changes update WORKFLOWS and README quick start. Preserve dated reports, immutable release notes and original experimental results; add a dated follow-up or a clearly marked historical note rather than rewriting the evidence. Use text labels alongside emojis and UTF-8. Avoid duplicate competing instructions. Record test scope, actual runtime evidence, and separate publication status from implementation and test status.

The index covers the known guide files from the available project update packages and current public entry-point documents. Additional files introduced outside those packages should be checked against the actual tracked Markdown inventory (`git ls-files '*.md'`).
