# Historical Date Explorer — v0.3.2

Status: date inventory (v0.3.2a) implemented, full-catalogue evidence pending. No new date search parameters or schema changes yet.

## Date inventory

The catalogue builder retains every own EAD `unitdate` in `nodes.raw_fields.dates`, with `value` and `attributes`. Existing `year_start`/`year_end` are coarse bounds derived only from supported normalized dates. The inventory reads the complete released database without a write connection, verifies the ZIP and database size and SHA-256 against the checked-in `browser-lab/catalogue-manifest.json`, and checks schema, source commit, status and row count. The current pinned catalogue is `catalogue-2026-12-18-v1`. No RAC API calls, EAD re-harvest, database rebuild, Pages deployment or release publication are involved.

Run the manual [03 Data – Historical Date Inventory](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-date-inventory.yml) workflow on main. It needs no inputs and downloads the pinned public release once. The summary contains the main counts and an artifact link. Download `rac-date-inventory-<run-id>-<attempt>.zip` for analysis; it contains the Markdown and JSON reports, not the database. Python 3.12 runs on GitHub Actions, not on the maintainer's Windows PowerShell 5.1 update workstation.

### Counting semantics

- Count catalogue nodes and individual `unitdate` fields separately; several fields may belong to one node. Distinguish resource and component nodes.
- Classify explicit ASCII ISO `YYYY`, `YYYY-MM`, `YYYY-MM-DD` and closed slash-separated intervals with independently classified endpoints. Check calendar validity, including leap days and reversed ranges. Partial-date bounds are *possible* bounds, not asserted days.
- Keep open intervals, unsupported normalized syntax, missing normal values and invalid dates visible. Do not infer dates from free text or fill gaps between separate intervals. Count nodes with multiple fields, disjoint possible intervals and a mixture of supported and unresolved dates.
- A node's precision class is the highest precision of any supported endpoint, not the certainty of its dating. Separately count nodes with an explicit single-day normalized value. Missing certainty attributes do not prove certainty; retain original certainty and type values, attribute names and examples in JSON. Text qualifiers are not interpreted at this stage.
- Report bounded examples (first five per field class, stable node order) and the most frequent unsupported normalized shapes. This is diagnostic sampling, not random or exhaustive example selection. No inherited dates are counted. The evidence describes dates attached to archival descriptions, not dates of all historical events mentioned in the documents.

## Next increments

1. v0.3.2b: use the observed distribution to design an indexed date model preserving each original field, endpoint precision and uncertainty. Evaluate a separate table (avoid confusing it with the existing schema-1 `node_dates` index). Preserve published schema-1 releases and design backward compatibility explicitly.
2. v0.3.2c: PowerShell `[datetime]` parameters `-Date`, `-DateFrom`, `-DateTo`, alongside existing year parameters; typed output where warranted. Equivalent date-only and combined text/date filters in Python and Browser/PWA. Distinguish overlap, containment, single-day dating and unresolved/coarse dates; verify three-client parity.
3. v0.3.2d: event-centred interactive timeline with day/month/year zoom, date windows, precision-aware counts and navigation into the visual archive hierarchy, fully offline where catalogue data permits.

Do not present the proposed parameters as existing functionality. Date inventory evidence must precede schema changes and precise search implementation.
