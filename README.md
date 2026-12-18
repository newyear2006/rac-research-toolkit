# RAC Research Toolkit

## Workflow Quick Start

| Task | Workflow |
|---|---|
| Push application changes | Automatic CI |
| Repeat browser tests | [Browser Integration Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml) |
| Test the complete catalogue | [Full Catalogue Tests](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-full-catalogue.yml) |
| Publish the application | [Deploy Production](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-deploy-production.yml) |
| Verify public installation | [Public Installation Test](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-public-installation.yml) |

No manual parameters are required for these browser workflows.

- [Complete workflow index](WORKFLOWS.md)
- [Browser application](https://newyear2006.github.io/rac-research-toolkit/)
- [Data repository](https://github.com/newyear2006/rac-research-data)
- [Development roadmap](ROADMAP.md)

## Historical monitor documentation (v0.2.1)



**Version 0.2.1 — Global Archive Monitor**

Independent research toolkit for the public [Rockefeller Archive Center](https://rockarch.org/) catalogue. Not affiliated with or endorsed by RAC.

The first module records how public catalogue availability changes over time. Future modules will support interactive archive exploration, citation resolution and targeted source discovery from books. This release does not implement those modules, bulk downloads or GitHub Pages.

## Reports

- [2026-12-17 — manual baseline](reports/2026/2026-12-17_RAC_Monitor_baseline.md)
- [All dated reports](reports/)
- [Methodology and limitations](docs/methodology.md)
- [Machine-readable baseline](data/baseline/2026-12-17.json)

Each successful run adds `reports/YYYY/YYYY-MM-DD_HHmmssfff_UTC_RAC_Monitor.md` and a matching raw snapshot under `data/snapshots/`. The latest successful summary is copied to `data/latest.json`. No prior report is overwritten. GitHub renders the Markdown directly; Pages is not needed.

## Set up on GitHub

1. Create a repository called `rac-research-toolkit` (public or private), with no initial files if uploading via Git.
2. Copy the complete starter directory, including `.github` and `.gitattributes`, into the repository and push it to the default branch (usually `main`). See the local commands below.
3. In **Settings → Actions → General**, allow GitHub Actions and the checkout/artifact actions. The workflow explicitly requests `contents: write` for `GITHUB_TOKEN`. If your repository/organization policies restrict writes, adjust them or use an approved branch strategy. No personal access token or RAC API key is required. Branch rules must allow the bot to push.
4. Open **Actions → RAC Archive Monitor → Run workflow**, select the default branch and run it manually once. Verify the offline self-test, collection step and push all pass. Check the newly generated report and `data/latest.json`.
5. The schedule runs at 04:23 UTC on the first of every month. GitHub may delay a scheduled run. Public repositories with no activity for 60 days can have schedules disabled; check Actions if a monthly report is missing.

Do not commit book files or downloaded archival PDFs.

## Windows / local use

Requirements: PowerShell 7.4+ (`pwsh`, not Windows PowerShell 5.1); Git for Windows if pushing via Git. No additional PowerShell packages are required. Run from the extracted repository root:

```powershell
pwsh -NoProfile -File ./tests/Test-Monitor.ps1
pwsh -NoProfile -File ./scripts/Update-Monitor.ps1
```

The self-test is offline; the second command makes live RAC API requests and writes files locally, but does not commit or push. Run only one local monitor at a time; don't overlap a local run and a remote workflow if you intend to push both. The initial local baseline is historical; the first automated run compares aggregates with it, not individual records.

For a new empty GitHub repository, from this directory:

```powershell
git init -b main
git add --all
git commit -m "Initialize RAC Research Toolkit v0.2.1"
git remote add origin https://github.com/YOUR-USERNAME/rac-research-toolkit.git
git push -u origin main
```

Replace `YOUR-USERNAME`; authenticate with Git Credential Manager or your normal Git setup. If you already initialized the remote, clone it and copy these files into it rather than force-pushing.

## Configuration

Edit `config/monitor.json` to add or remove a collection (`id`, `name`). Use verified DIMES collection IDs, not truncated console display values. Start with small scopes. The supplied configuration has four full Minimap scopes (`collections`) and three filtered scopes (`online_scopes`), 27 initial requests per successful run (including the 12 start-year filters, excluding retries), followed by bounded dynamic global discovery, a five-second pause before each request and up to three attempts for temporary failures. Keep RG 12 in `collections`: it is the paired filtered/unfiltered control. IDs must be unique across both lists. There are no PDF, IIIF or GitHub-export requests in the schedule. The four collections and baseline values come from the researcher's measurements.

## Failure behaviour

Version 0.2.1 retains the proven PowerShell `Invoke-WebRequest` with its standard request headers. No client or identity fallback is attempted. HTTP 403 stops immediately. The connection and individual read timeouts use the configured timeout; the workflow also has its existing overall job timeout. See [methodology](docs/methodology.md).

HTTP or validation failures stop the run and do not advance the prior successful measurement. The GitHub workflow commits only after a successful collection step. Partial response files and request logs are kept in `.monitor-work/` locally and uploaded as short-lived diagnostics on collection failure in Actions. A push conflict fails rather than overwriting remote history. If a local filesystem failure occurs during publication, inspect the output directories before rerunning. The output files are not a multi-file database transaction.

## Development status

The project includes offline synthetic self-tests, including count validation, case-sensitive URI matching, change detection and report rendering. Versions 0.1.1 and 0.2.0 and the separate collection-discovery, global-inventory and date-range previews passed live workflow tests. The integrated v0.2.1 release requires a new successful workflow run; its first global snapshot establishes the production baseline. Synthetic tests do not establish completeness of the live RAC API. See [methodology](docs/methodology.md).

## Extended statistics (v0.2.0)

The monthly report now includes six object-list measurements (two general counts and four online media counts), with values at or above 10,000 explicitly marked as potentially capped. Three large online-filtered scopes are measured: Rockefeller Foundation, Ford Foundation and Social Science Research Council. Their denominators include all descendants, not just archival objects. The control reuses the already fetched full RG 12 Minimap and adds one filtered request. A mismatch fails the run rather than publishing an unreliable observation.

New data is stored in the `extended` member of `summary.json`/`latest.json` (old summary fields retain their meaning). The raw `online_minimap_<id>.json` files and `online_scope_changes.json` are in the same dated snapshot. Only comparable production snapshots generate membership events; the separate preview artifacts remain experimental measurements. The original full-scope comparison is unchanged. The manual preview workflow is retained for optional date-range experiments. No PDF, manifest or bulk catalogue downloads are added.

## Global online inventory (v0.2.1)

The monthly monitor now includes the validated grouped search, root-detail checks, filtered Minimaps, RF direct-child breakdown and 12 start-year queries. With the 27 groups and 28 RF children observed on 2026-12-18, the supplied configuration needs approximately **108 logical API requests** (excluding retries). The exact count is dynamic. The first 27 are the previous 15 plus 12 date queries; the remaining approximately 81 reuse six earlier observations. Calls remain sequential with at least five seconds between attempts. The workflow retains its monthly schedule and manual trigger; the overall timeout is 60 minutes. The separate previews remain manually available.

A successful production run must have an exact numeric reconciliation with the online facet measured at the beginning and end, a terminated grouped search, no conflicting observed titles, and a matching RF child union and descendant-count sum. Earlier monitored online URIs must appear in the global union. Failure leaves `data/latest.json` and all published reports unchanged in CI; the failed-stage diagnostic artifact contains partial results when available. Numeric reconciliation does not establish an atomic snapshot or independently prove completeness.

Each successful dated snapshot includes:

- `global/online-inventory.json`: complete observed URI union with titles, main scope and RF child membership, and raw-source references.
- `global/online-index.min.json`: compact browser-friendly index; no API calls are needed to read it. Its current path is `global_inventory.compact_index_path` in `data/latest.json`, relative to `data/`.
- `global/summary.json`, `global/report.md`, `global/requests.jsonl` and original API response files, with explicit provenance for same-run reuse. For a full Minimap reused to calculate an online set, the filtered representation is calculated in memory and not saved as a fabricated API response.
- `global/global_changes.json`: exact case-sensitive URI comparison against the previous reconciled production snapshot, including entry, exit, title change and scope-membership changes. The first production run has no earlier global comparison.

Date filters report indexed start years, not the creation date of each document; counts at or above 10,000 remain potentially capped. No sum is interpreted as the total number of dated documents. The global inventory is an index of online catalogue records, not a PDF, page or full-text index. The total number of all unique archive objects remains unmeasured. No PDF, manifest or archival content is downloaded.

The preview measurements on 2026-12-18 observed 23,902 online records (23,899 objects and three collections), 27 groups, and 19,479 RF online objects in 28 direct-child scopes. Those figures are reference observations, not fixed expectations and not backfilled production snapshots.
