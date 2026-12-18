# Workflow index

Repository: `rac-research-toolkit`. Naming convention adopted 2026-12-18.

Numeric prefixes provide a visual grouping in the GitHub Actions sidebar. Workflow filenames remain stable. This change only updates displayed names; triggers, permissions, inputs, and jobs are unchanged.

| Category | Name | Purpose |
|---|---|---|
| 01 | [🚀 CD – Prepare SQLite Provider Release](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/prepare-sqlite-provider-release.yml) | Manual; prepares software release draft; owner approves publication. |
| 02 | [🔨 CI – Browser Integration Tests (optional Pages deploy)](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml) | Manual; currently combined CI/CD. All four inputs false = fixtures; full_catalogue = full catalogue; publish + mirror_catalogue + verify_public_installation = public deployment and fresh-profile test. |
| 03 | [📦 Data – Analyse Bulk EAD and METS](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/bulk-metadata.yml) | Manual; bulk source metadata analysis, no live RAC API calls. |
| 03 | [📦 Data – Build Catalogue and Statistics](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-statistics.yml) | Manual; build index and report; no release publication. |
| 03 | [📦 Data – Generate SVG Reports](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/visual-reporting.yml) | Manual; offline reporting; optional publish input. |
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
- 05 Backup: reserved; no backup workflow implemented by this patch.
- 06 Maintenance: runtime/dependency checks; no automatic destructive cleanup.
- 07 Lab: experiments; manual by default. Keep paused probes paused.

Keep workflow filenames stable. Check workflow_run filters, status checks, and any external tools using the displayed workflow names before renaming.

## Next refactor (not implemented here)

Separate browser integration tests from production Pages deployment. Use reusable workflow(s) for shared build and test logic; production deployment must use a tested commit, preserve the current Pages origin/OPFS compatibility, keep the same existing Pages environment, and offer an explicit optional full public installation check. A development preview must not replace the production site. Until that refactor, the existing combined workflow retains its four inputs.

For now: all four inputs false = fixture tests; full_catalogue true only = full local catalogue test; publish, mirror_catalogue and verify_public_installation true, full_catalogue false = publish and verify the live site.
