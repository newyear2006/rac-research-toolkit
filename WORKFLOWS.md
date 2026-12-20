# Workflow index

Repository: `rac-research-toolkit`. Naming convention adopted 2026-12-18.

Numeric prefixes provide a visual grouping in the GitHub Actions sidebar. Workflow filenames remain stable. Browser CI and CD are now separate. The original integration workflow filename is retained; the other workflow filenames remain stable.

| Category | Name | Purpose |
|---|---|---|
| 01 | [🚀 CD – Prepare SQLite Provider Release](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/prepare-sqlite-provider-release.yml) | Manual; prepares software release draft; owner approves publication. |
| 01 | [🚀 CD – Deploy Production](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-deploy-production.yml) | Manual, main only; build, required Chromium/Firefox tests and full catalogue check, mirror, deploy, live range probe. |
| 02 | [🔨 CI – Browser Integration Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml) | Automatic on relevant changes, or manual; build, unit tests (including visual layout), small fixtures, visual explorer and offline restart checks, diagnostic WebKit. |
| 02 | [🔨 CI – Full Catalogue Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-full-catalogue.yml) | Manual; full catalogue and fixture tests; no deployment. |
| 02 | [🔨 CI – Public Installation Test](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-public-installation.yml) | Manual, main only; tests current published build, one full automatic download. |
| 02 | [🔨 CI – Three-Client Integration Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/three-client-integration.yml) | Manual, no parameters; compares the pinned catalogue across native PowerShell, Python and browser/OPFS; verifies research-list exchange. |
| 03 | [📦 Data – Analyse Bulk EAD and METS](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/bulk-metadata.yml) | Manual; bulk source metadata analysis, no live RAC API calls. |
| 03 | [📦 Data – Build Catalogue and Statistics](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-statistics.yml) | Manual; build index and report; no release publication. |
| 03 | [📦 Data – Historical Date Inventory](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-date-inventory.yml) | Manual, no parameters; verify pinned catalogue and inventory original EAD dates; summary and JSON/Markdown artifact only. |
| 03 | [📦 Data – Historical Date Model and Search Benchmark](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-model-benchmark.yml) | Manual, no parameters; verified pinned catalogue, disposable date/FTS experiments, size and timing evidence only. |
| 03 | [📦 Data – Catalogue Schema 2 Candidate](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-schema2-preview.yml) | Manual, no parameters; derive an unpublished candidate from pinned schema 1, verify core identity, indexes, legacy search and three-client integration; small evidence plus separate candidate package, no publication. |
| 03 | [📦 Data – METS Media Inventory](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-media-inventory.yml) | Manual, no parameters; inventory the pinned public METS tree, compact evidence and separate full register; no media requests or publication. |
| 03 | [📦 Data – Media Identity Preview](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-media-identity.yml) | Manual; `live_metadata` opt-in for at most eight public detail GETs, no media calls; compact and full evidence only. |
| 03 | [📦 Data – Media Availability Register Preview](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-media-register.yml) | Manual, no inputs; pinned raw identity evidence and V2 catalogue join, GitHub only; no RAC requests or publication. |
| 03 | [📦 Data – Media Offline Identity Crosswalk](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-media-offline-crosswalk.yml) | Manual, no inputs; pinned V2, saved online index, original METS and identity controls; GitHub only; no RAC requests or publication. |
| 03 | [📦 Data – Online Discovery Register Candidate](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-online-discovery-register.yml) | Manual, no inputs; pinned compact evidence and V2, deterministic sidecar and manifest; unpublished candidate and compact evidence; no RAC/media requests. |
| 03 | [📦 Data – IIIF Thumbnail Inventory](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-thumbnail-inventory.yml) | Manual, no inputs; pinned EAD/METS, V2 and published online register; offline photo candidate evidence only; no RAC/manifest/image requests. |
| 03 | [📦 Data – Generate SVG Reports](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/visual-reporting.yml) | Manual; offline reporting, exact historical input verification; optional publish input (false for preview). |
| 04 | [📊 Monitoring – Browser and CORS Compatibility](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-compatibility-monitor.yml) | Scheduled and manual; public Pages probes, no full catalogue download. |
| 04 | [📊 Monitoring – RAC Archive Monitor](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/monitor.yml) | Scheduled and manual; productive archive monitoring. |
| 06 | [🧹 Maintenance – Check Action Runtimes](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/action-runtime-check.yml) | Automatic on workflow changes and manual; checks the reviewed runtime baseline. |
| 07 | [🧪 Lab – Batch Metadata Discovery](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/batch-metadata.yml) | Manual; metadata API experiment. |
| 07 | [🧪 Lab – Collection Discovery](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/collection-discovery.yml) | Manual; discovery experiment. |
| 07 | [🧪 Lab – Digital Asset Inventory (paused)](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/digital-asset-inventory.yml) | Manual; direct digital-asset access paused after HTTP 403; do not run without reviewing access conditions. |
| 07 | [🧪 Lab – EAD and METS Crosswalk](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/ead-mets-crosswalk.yml) | Manual; metadata crosswalk experiment. |
| 07 | [🧪 Lab – Extended Statistics](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/extended-statistics.yml) | Manual; exploratory statistics. |
| 07 | [🧪 Lab – Global Online Inventory](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/global-online-inventory.yml) | Manual; exploratory online inventory. |
| 07 | [🧪 Lab – METS Metadata Discovery](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/mets-metadata-discovery.yml) | Manual; historical metadata experiment. |
| 07 | [🧪 Lab – Parallel Metadata Probe](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/parallel-probe.yml) | Manual; controlled concurrency experiment, not routine monitoring. |
| 07 | [🧪 Lab – RAC API Diagnostics](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/rac-api-diagnostics.yml) | Manual; historical API troubleshooting, run only when needed. |

## Rules

- 01 CD: explicit publication or release preparation. Production deployment must never be a default test side effect.
- 02 CI: builds and verification; use fixed input versions for reproducibility.
- 03 Data: processing public archive metadata.
- 04 Monitoring: scheduled measurements; keep RAC request limits and existing schedules.
- 05 Backup: reserved; no automated backup workflow.
- 06 Maintenance: runtime/dependency checks; no automatic destructive cleanup.
- 07 Lab: experiments; manual by default. Keep paused probes paused.

Keep workflow filenames stable. Check workflow_run filters, status checks, and any external tools using the displayed workflow names before renaming.

## Browser workflows: no parameters

The four browser entry points (plus Three-Client Integration Tests) have zero manual input fields. Build and unit tests share the same tested site artifact with browser tests; no separate duplicate build workflow. The integration workflow exposes only internal `workflow_call` inputs, not dispatch inputs. The existing browser test workflow URL is unchanged. Chromium and Firefox are required; Linux WebKit and macOS 26 ARM64 remain diagnostic in the normal integration workflow; both are skipped in full-catalogue and production runs to avoid unnecessary runner queues. The build artifact is the development preview; no second public site or OPFS namespace is introduced.

Production publication always tests the exact commit and mirrors the pinned catalogue; it is manual and main-only, using the existing `github-pages` environment. Production and the standalone public installation check share a concurrency group (GitHub may replace a queued run with a newer pending one). A successful live range probe is not a full download test. The public installation workflow validates the deployed manifest against the checked-out pinned catalogue, records both test and deployment commits, and rejects a deployment change at restart. Run it after deployment when desired; no user-selected SHA needed. If the deployed catalogue differs from main, deploy the intended catalogue before testing. The preflight uses only small JSON files.

A successful production run is not an immutable release; the current data and provider release tags remain unchanged. The production URL, OPFS names and app code are unchanged by this refactor. No new development website, backup automation or dependency updater is implemented here.

## Three-client integration and UX

Ordinary CI also checks Python/WASM parity on identical synthetic database bytes. Run **Three-Client Integration Tests** after relevant search, hierarchy, selection-format or provider changes; it uses one full catalogue download and never publishes. See [Three-client integration and research-first UX](docs/three-client-integration.md).

## If production verification fails

Inspect the failed job before rerunning. The `deploy` job publishes before `live-cors` checks the public origin; failure of that final check does not roll back Pages. Inspect `pages-cors.json` (stage, error, probes) and `public-build.txt`. A closed diagnostic panel must be opened by the browser test; do not make JSON visible by default or weaken the mirror check. If deployment succeeded, a manual [Browser and CORS Compatibility](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-compatibility-monitor.yml) run can measure current public reachability without a second deployment or full download. A separate [Public Installation Test](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-public-installation.yml) verifies the full download and offline restart. For the dated evidence and remaining limits see [Roadmap](ROADMAP.md).

## Licensing checkpoint evidence

Manual [OpenTimestamps checkpoint](.github/workflows/timestamp-checkpoint.yml): read-only job; requires the exact public data-repository commit, emits a deterministic manifest of both Git trees and a calendar receipt if successful. See [timestamping](docs/timestamping.md). No scheduled run or auto-push.
