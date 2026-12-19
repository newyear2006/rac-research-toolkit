# Visual reporting (v0.2.2a, visual edition v2)

Independent analysis of saved DIMES observations, not an official RAC report.

Python 3 standard library only. No API requests, external services, scripts inside SVG or remote fonts. The regular monitor generates charts after successful inventory collection and before committing. A renderer failure prevents the workflow from publishing a partial report. The API toolkit version in summary.json remains 0.2.1; the renderer has its own version v2.

For an offline test: Actions → 03 📦 Data – Generate SVG Reports, leave `publish` false. It renders all automated snapshots from the checked-out branch and uploads the reports directory as an artifact. If satisfied, run again with `publish` true to commit charts and links. The manual baseline report itself is not modified; its transcribed documents count is used as a clearly marked history point where present. No new RAC requests. Do not start multiple RAC workflows together.

Local usage (Python 3.9+):

```
python -m unittest discover -s tests -p test_render_reports.py
python scripts/render_reports.py --all
```

Without `--all`, only the snapshot referenced by data/latest.json is rendered. Each observation gets a separate `*_RAC_Monitor_v2.md` with the original tables, linked from `reports/latest.md` for the latest saved observation. The original dated Markdown and v1 SVGs are untouched. Earlier observations get only charts supported by their saved observations. The history chart uses earlier observations only, in observation order (not a time-proportional axis), at most 12 points. No inference of unmeasured values. The manually transcribed baseline is marked with an asterisk. Diagnostic observations outside the saved production snapshots are not automatically imported.

## Publication and citation

New files live in `reports/<year>/assets/<run_id>/v2/`; earlier v1 files remain frozen. Each manifest lists exact SHA-256 hashes of the images and saved source summary/history inputs. An existing image directory is verified, not regenerated. A changed image or source summary triggers an error; a correction should use a new version/path, never silently overwrite the published one. Commit the entire directory. Git attributes preserve image bytes on Windows as well.

Use a commit-pinned raw image URL for blogs, e.g. `https://raw.githubusercontent.com/newyear2006/rac-research-toolkit/<commit>/reports/<year>/assets/<run_id>/v2/online-distribution.svg` (replace placeholders with actual values). Link back to the report at the same commit, and cite the observation date, RAC/DIMES and this independent toolkit. External platforms may require PNG rather than SVG; export locally if needed. No automatic PNG conversion is included in this release.

## Methodological cautions

- The composition ring is drawn only when the global inventory reconciles numerically, the scopes have no observed overlaps, and the RF breakdown accounts for its full online membership. Otherwise use scope bars, not a purported partition.
- Coverage bars exclude collection roots from both sides; descendant denominators include archival hierarchy levels. Separate selected-object coverage uses object-only denominators.
- Date values at the 10,000 threshold remain explicitly marked as potentially capped; no inference of actual document creation dates.
- Creator, subject and media counts are returned facet assignments, not necessarily distinct objects or exhaustive lists.
- The history axis is truncated and explicitly marked. No indication of newly digitized assets from catalogue assignment changes alone.

## Visual edition v2

- Intrinsic chart width is 1,080 instead of 1,200 pixels (height scales proportionally); the GitHub report requests 90% image width and links to the SVG. Actual size depends on viewport and GitHub rendering. Separate headings, borders and horizontal rules identify each chart.
- The moving [latest overview](../reports/latest.md) is generated from `data/latest.json`, after successful rendering. It links the exact dated report; it is not itself an immutable citation. The monitor and existing offline reporting workflow already stage `reports/`, so no new API calls or workflow permissions are required.
- The online treemap and sunburst represent the same unique observed online descriptions. The outer ring/expanded rectangles show only the verified RF direct-child breakdown; other scopes are intentionally unexpanded. Zero-online scopes have no area. A failed membership or count reconciliation suppresses these charts.
- The RF total treemap uses all descriptions in its direct-child scopes including each child root, excluding the RF root. It requires the separately reconciled descendant totals. This chart includes zero-online groups; it is not an archive-wide total.
- These are counts of descriptions, not storage bytes, physical boxes, pages or digitization dates. A deeper all-archive hierarchy will require a separately defined EAD/SQLite catalogue analysis; do not combine the different snapshots or identity systems. Full names and exact counts are in the report tables. Static SVGs use no JavaScript and are accessible offline.
