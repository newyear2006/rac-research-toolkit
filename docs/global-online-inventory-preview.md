# Global Online Inventory — v0.2.1 preview 2

This standalone, manual-only workflow extends the validated Collection Discovery preview. It does not modify the production monitor, publish a report to the repository, deploy Pages, or download PDFs. It requires the existing v0.2.0 toolkit and PowerShell 7.4+.

## Run

Actions → **RAC Global Online Inventory (preview)** → Run workflow (main).

Leave `include_rf_breakdown` unchecked for the first run. This discovers the global group candidates and inventories each of them. Checking it additionally repeats the RF direct-child reconciliation in the same observation window and adds validated subgroup memberships to the index. It does not import historical memberships from another observation. The option costs about 29 extra calls at the currently known hierarchy size.

Local equivalents:

```powershell
pwsh -NoProfile -File ./scripts/Measure-GlobalOnlineInventory.ps1 -SelfTest
pwsh -NoProfile -File ./scripts/Measure-GlobalOnlineInventory.ps1
pwsh -NoProfile -File ./scripts/Measure-GlobalOnlineInventory.ps1 -IncludeRfBreakdown
```

## Method

1. Fetch `/facets` before the observation.
2. Fetch `/search?online=true&limit=50`. Follow at most five pages, accepting only the same HTTPS API host, path and filter, with offsets increasing by 50. Stop on no next link, empty page or a page adding no new groups. Record the reason and any duplicate group rows. Do not equate reported cardinality with an exact number of groups.
3. For each distinct collection or object URI, request its detail to establish its own online status. For collections also request `/collections/{id}/minimap?online=true`. Unknown URI types are recorded but not fetched. All data are validated before inclusion. Collection detail is necessary because Minimap excludes the scope itself.
4. Construct an ordinal, case-sensitive URI union, retaining all observed scope memberships and source files. Conflicting titles are preserved rather than silently resolved. Multiple group memberships are not double-counted. The index is sorted by URI for reproducible comparison, not by search order.
5. Optionally refresh the RF hierarchy and compare the union of online child scopes, including direct online children themselves, with the RF parent online set. Attach subgroup memberships only if the sets match exactly without overlap. This is a separate reconciliation, not an additional contribution to global totals.
6. Fetch `/facets` again. Compare the number of unique observed object and collection URIs together with both global facet values. Keep objects and collections separate in the report. The resulting difference is signed; it is not a set of identified missing records.

With 27 collection candidates, two search pages, and two facet calls, 58 logical requests are expected (87 with 28 RF children). Counts vary with actual search results. The script has hard logical ceilings of five search pages, 100 unique group candidates and 260 total calls; optional subtrees may exhaust the budget. The existing HTTP module enforces a delay of at least five seconds per attempt, bounded retries for transient errors, and immediate stop on 403; it does not switch clients. A failed next page is retained as a failed/partial observation, not treated as an empty page.

## Outputs

Download the workflow artifact `rac-global-online-inventory-<run_id>-<attempt>`.

- `report.md`: human-readable summary, also shown in the Actions step summary.
- `summary.json`: observation window, search pages, stop reason, per-scope counters, reconciliation and assessment.
- `online-inventory.json`: URI-sorted observed records, scope labels, optional RF breakdown, metadata provenance and assessment.
- `requests.jsonl`: HTTP status, timestamps, diagnostics and SHA-256 of successfully stored response bytes.
- Original JSON response files and HTTP diagnostics (if applicable).

`complete` means the programmed measurement finished; it does not assert archive-wide completeness. `numerically_reconciled` means the unique record count matches both stable global facet readings, no unsupported groups or title conflicts were found, pagination ended with no next or an empty page, and any requested RF reconciliation passed. An empty page with a next link is still a documented anomaly. `completed_with_uncertainty` means the measurement finished but these checks were not all met. `partial` means an error interrupted the measurement; the partial index is for diagnosis only. No output is promoted automatically into a production index.

A stable global count is not evidence that the underlying membership was stable throughout the observation. Equal counts are not proof that the union is the entire archive's online set; indexing lag, group-less records, missing groups, concurrent updates, and different endpoint semantics remain possible. Online flags do not prove PDF availability or document completeness. Descendant totals include gliederung/collection records and must not be used as an object-only denominator. This module does not establish a total global object count.

The index stores public metadata, not books or document contents. Review the artifact before publishing it. The API metadata licensing and best practices are documented by RAC: https://docs.rockarch.org/argo-docs/ .

## Technical sources

- https://docs.rockarch.org/argo-docs/use-api/
- https://docs.rockarch.org/argo-docs/endpoints-parameters
- https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/views.py
- https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/serializers.py

Offline self-tests are included for URI case sensitivity, overlap, title conflict, reconciliation, invalid/offline/duplicate hits and pagination URL validation. The workflow runs them before making live calls.
