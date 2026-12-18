# RAC Research Toolkit

**Version 0.2.0 — Extended Archive Monitor**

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

Do not enable Pages yet. Do not commit book files or downloaded archival PDFs.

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
git commit -m "Initialize RAC Research Toolkit v0.2.0"
git remote add origin https://github.com/YOUR-USERNAME/rac-research-toolkit.git
git push -u origin main
```

Replace `YOUR-USERNAME`; authenticate with Git Credential Manager or your normal Git setup. If you already initialized the remote, clone it and copy these files into it rather than force-pushing.

## Configuration

Edit `config/monitor.json` to add or remove a collection (`id`, `name`). Use verified DIMES collection IDs, not truncated console display values. Start with small scopes. The supplied configuration has four full Minimap scopes (`collections`) and three filtered scopes (`online_scopes`), 15 requests per successful run (excluding retries), a five-second pause before each request and up to three attempts for temporary failures. Keep RG 12 in `collections`: it is the paired filtered/unfiltered control. IDs must be unique across both lists. There are no PDF, IIIF or GitHub-export requests in the schedule. The four collections and baseline values come from the researcher's measurements.

## Failure behaviour

Version 0.2.0 retains the proven PowerShell `Invoke-WebRequest` with its standard request headers. No client or identity fallback is attempted. HTTP 403 stops immediately. The connection and individual read timeouts use the configured timeout; the workflow also has its existing overall job timeout. See [methodology](docs/methodology.md).

HTTP or validation failures stop the run and do not advance the prior successful measurement. The GitHub workflow commits only after a successful collection step. Partial response files and request logs are kept in `.monitor-work/` locally and uploaded as short-lived diagnostics on collection failure in Actions. A push conflict fails rather than overwriting remote history. If a local filesystem failure occurs during publication, inspect the output directories before rerunning. The output files are not a multi-file database transaction.

## Development status

The project includes offline synthetic self-tests, including count validation, case-sensitive URI matching, change detection and report rendering. Version 0.1.1 and the separate v0.2.0 preview passed live workflow tests. The integrated v0.2.0 monitor needs a new successful workflow run; its first filtered-scope snapshot is the production baseline for those scopes. Synthetic tests do not establish completeness of the live RAC API. See [methodology](docs/methodology.md).

## Extended statistics (v0.2.0)

The monthly report now includes six object-list measurements (two general counts and four online media counts), with values at or above 10,000 explicitly marked as potentially capped. Three large online-filtered scopes are measured: Rockefeller Foundation, Ford Foundation and Social Science Research Council. Their denominators include all descendants, not just archival objects. The control reuses the already fetched full RG 12 Minimap and adds one filtered request. A mismatch fails the run rather than publishing an unreliable observation.

New data is stored in the `extended` member of `summary.json`/`latest.json` (old summary fields retain their meaning). The raw `online_minimap_<id>.json` files and `online_scope_changes.json` are in the same dated snapshot. Only comparable production snapshots generate membership events; the separate preview artifacts remain experimental measurements. The original full-scope comparison is unchanged. The manual preview workflow is retained for optional date-range experiments. No PDF, manifest or bulk catalogue downloads are added.
