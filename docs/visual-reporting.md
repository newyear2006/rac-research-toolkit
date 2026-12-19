# Visual reporting (v0.2.2a, visual edition v4)

Independent analysis of saved DIMES observations, not an official RAC report.

Python 3 standard library only. No API requests, external services, scripts inside SVG or remote fonts. The regular monitor generates charts after successful inventory collection and before committing. A renderer failure prevents the workflow from publishing a partial report. The API toolkit version in summary.json remains 0.2.1; the renderer has its own version v4.

For an offline test: Actions → 03 📦 Data – Generate SVG Reports, leave `publish` false. It renders all automated snapshots from the checked-out branch and uploads the reports directory as an artifact. If satisfied, run again with `publish` true to commit charts and links. The manual baseline report itself is not modified; its transcribed documents count is used as a clearly marked history point where present. No new RAC requests. Do not start multiple RAC workflows together.

Optional local usage in an environment with Python 3.9+ (not required for the maintainer's Windows PowerShell 5.1 repository-update process):

```
python -m unittest discover -s tests -p test_render_reports.py
python -m unittest discover -s tests -p test_verify_report_inputs.py
python scripts/verify_report_inputs.py
python scripts/render_reports.py --all
```

Without `--all`, only the snapshot referenced by data/latest.json is rendered. Each observation gets a complete `*_RAC_Monitor_v4.md` with the original tables, linked from `reports/latest.md` for the latest saved observation. For new monitor runs, this is the only dated report published under `reports/`: the original text is retained as `data/snapshots/<run_id>/report-source.md.txt` for reproducible rendering (relative Markdown links in this input are intended for the final report location). Its exact bytes are hashed in the new visual manifest. Previously published plain Markdown reports and visual editions remain untouched and are still accepted as rendering inputs. Earlier observations get only charts supported by their saved observations. The history chart uses earlier observations only, in observation order (not a time-proportional axis), at most 12 points. No inference of unmeasured values. The manually transcribed baseline is marked with an asterisk. Diagnostic observations outside the saved production snapshots are not automatically imported.

## Publication and citation

After a successful monitor push, the workflow summary links directly to the complete dated report at the published commit, the moving latest overview and the saved observation. It does not publish report links before the push succeeds. This reporting-only change does not alter the measurement schedule, API requests or browser application.

New files live in `reports/<year>/assets/<run_id>/v4/`; earlier v1–v3 files remain frozen. Each manifest lists exact SHA-256 hashes of the images and saved source summary/history inputs. An existing image directory is verified, not regenerated. A changed image or source summary triggers an error; a correction should use a new version/path, never silently overwrite the published one. Commit the entire directory. Git attributes preserve image bytes, manifests, snapshot JSON/JSONL and historical baseline JSON on Windows as well.

### Existing Windows checkouts

An older working tree may still contain CRLF bytes from before the relevant Git attributes were introduced. The Python verifier checks the exact hashes of all historical summary and baseline inputs referenced by the published manifests (all editions). It does not normalize or write files by default. Its optional `--repair-line-endings` mode remains available in environments with Python. It validates all inputs first and writes only CRLF-to-LF candidates whose bytes match the existing published SHA-256 exactly. Any other difference or conflicting published hashes causes a failure.

For the maintainer's Windows PowerShell 5.1 update process, no local Python installation is required. The two known checkout-only discrepancies and their expected hashes are recorded in [the dated validation record](validation-2026-12-19.md#historical-byte-integrity-on-windows). Use a byte-preserving PowerShell repair: verify the original hash; if different, replace only CRLF with LF in a candidate byte array and compare its SHA-256 with the published hash before writing. Validate all candidates before writing any file; stop if any candidate differs from the published hash. Use a byte-preserving encoding (ISO-8859-1 for the temporary conversion) or direct byte operations, not `Get-Content`/`Set-Content`, which can change encoding or final newlines. Verify the resulting files with `Get-FileHash -Algorithm SHA256` and stop if `git diff --exit-code -- data/ reports/` or the corresponding staged diff reports changes. Do not stage historical files as part of this checkout repair.

Run the existing Visual Reporting workflow on `main` with `publish: false` for the Python verifier, its regression tests, renderer tests and complete offline render. Never regenerate hashes to conceal a mismatch. The renderer and CI retain their original strict byte checks.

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

## Visual edition v3: discover collections directly

The v2 section above describes the historical edition. The v3 renderer wrote
`reports/<year>/assets/<run_id>/v3/` and `*_RAC_Monitor_v3.md`; it does not change v1/v2
assets or dated Markdown. `reports/latest.md` points to the current edition after a
successful render. All chart counts, reconciliation rules and layouts are inherited
from v2.

Every data rectangle and sector in the online treemap, online sunburst and RF total
treemap has a native SVG `title` with the full source name, observed hierarchy path,
exact count and unit, share of the chart population and (where expanded) share of
its parent. `desc` distinguishes the saved observation from the live link. Visible
labels do not intercept pointer events. Parent outlines are independently linked;
the outline, not the entire parent rectangle, is the interactive target. The
separate RF root-record segment, if present, is marked as a self record, not another
collection. Zero-area nodes are still absent; consult the report tables for them.

Links are built only from the observed `/collections/<identifier>` URIs, with the
fixed HTTPS origin `https://dimes.rockarch.org`. Unexpected URI forms receive a
native title but no link. No URL is guessed from a display label. No link requests,
JavaScript, or additional external libraries are introduced by report generation.
A user-activated link opens a live DIMES description, whose current state may differ
from the saved observation. The link does not establish that the collection is
currently digitized or accessible. This edition does not resolve DIMES identifiers
to the local SQLite catalogue.

### Native vs enhanced exploration

- Download and open the SVG as a standalone browser document for native hover and
  links. The browser controls tooltip appearance; multiline display varies. GitHub
  Markdown embeds images in a non-interactive context, so hover and internal links
  are not guaranteed there. The image links in the report open the SVG file view;
  use the download/raw option and open the file locally if necessary. Touch users
  can follow links directly but cannot rely on hover; retain the report tables.
- `.archive-node` elements expose `data-full-name`, `data-path` (JSON array of full
  titles), `data-count`, `data-unit`, `data-total`, `data-population`, `data-uri`,
  `data-url`, `data-kind` (`scope` or `self`) and, where available,
  `data-parent-name`/`data-parent-count`. The outer SVG has `data-observation`.
  Percentages can be computed without parsing tooltip text. A future inline HTML
  enhancement should read these attributes, preserve accessible labels and native
  links, and only remove the direct child `title` after successfully installing its
  own hover/focus/touch UI. Do not remove the root SVG title or descriptions; do not
  rewrite the versioned source files. Render metadata as text, not untrusted HTML.
- HTML exploration, breadcrumb navigation, local SQLite drill-down and touch detail
  panels are future work. This edition intentionally adds only native links and
  structured metadata.

Run the existing offline visual-reporting workflow to generate v3 from saved
observations. Its `publish` input controls whether to commit results; no RAC API
calls are made. Regression tests cover full names, counts and paths, escaped XML,
restricted URL generation, root-record identity and preservation of v2 files.


## Visual edition v4: native drill-down

The new immutable edition uses separate SVG documents in the same versioned
folder. Open `online-treemap.svg` or `online-sunburst.svg` as a standalone SVG
via GitHub Raw (or download all the SVGs together). Use **Explore RF** or the
RF parent outline / inner ring to open `online-treemap-rf.svg` or
`online-sunburst-rf.svg`. **Back to overview** returns to the corresponding
whole-online-inventory view, and **Switch chart** switches between treemap and
sunburst at the current scope. **Open RF in DIMES** is a separate, visible live
link. Other nodes without a saved breakdown still open their verified DIMES
collection directly. There is no custom mouse-button handling or JavaScript.
Use Tab and Enter or touch the visible navigation targets; hover is optional.

The RF detail charts use RF online descriptions as their local denominator.
Tooltips retain the full path, local share and global online share; the latter
uses `data-global-total`. `data-total` always describes the current chart.
`data-url` retains the validated live resource URL even when the primary SVG
`href` is a relative drill-down link; `data-drill-href` and `data-action`
(`drill`, `external`, `none`) identify the primary interaction. HTML clients
should consume these attributes without scraping tooltip text. The total-size
RF treemap remains a distinct metric and does not imply online availability.

Only the reconciled saved RF direct-child breakdown is expanded. No deeper
scope memberships are invented, no requests are made and no subdivision is
created for scopes without observed children. Both new SVGs are recorded in the
same SHA-256 manifest. The older editions are retained. The maintainer confirmed
standalone GitHub Raw navigation, tooltips, live DIMES links and workflow summary
links on 2026-12-19 (8/8 practical checks; browser not specified). See the
[validation checkpoint](validation-2026-12-19.md#monitor-visual-edition-v4).
Markdown image embedding is still static. The future Visual Archive Explorer (v0.3.1) will add dynamic local SQLite
navigation and accessible HTML interaction; it is not implemented by this edition.
