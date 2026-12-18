# Measurement methodology — version 0.2.0

## Scope and reproducibility

This monitor measures the publicly exposed catalogue, not the physical holdings or internal preservation systems. It uses the official, unauthenticated GET API. Every successful run records UTC start/end times, per-request times and statuses, SHA-256 of stored response bytes, configuration, source Git commit (where available), normalized summary and dated report. JSON response body bytes exposed by the HTTP client (after transport decompression, if applicable) are stored without reserialization. A run is sequential, not a transactional point-in-time snapshot of RAC; the index may change between requests. The local SHA-256 identifies the captured response, not an independently authenticated statement by RAC.

## Global metrics

`GET https://api.rockarch.org/facets` — `online.doc_count` is the aggregation of index records with `online=true`. It is not a PDF, page or unique digital object count. The ordinary paginated endpoint's `count=10000` is not used as a global total. `format` buckets are media assignments, may overlap and may not cover all records. Their sum is not a denominator for a global online-coverage ratio. A bucket that is absent is not treated as zero. Creator and subject are nested top-bucket aggregations; raw returned buckets are stored, not extrapolated. `min_date.value` and `max_date.value` are recorded as returned; no historical date interpretation is applied.

## Collection metrics

`GET https://api.rockarch.org/collections/{id}/minimap` without query filters. A valid response has `total == total_hits == hits.length`, unique case-sensitive URIs, recognizable `/objects/` or `/collections/` paths, string titles and Boolean online status. Object coverage = 100 × online objects / objects. It is undefined when no objects exist; collections never enter that denominator. Online collections are counted separately. Unknown types/statuses or inconsistent counts cause failure, not silently imputed values. A successful check establishes internal response consistency, not independent index completeness. The root collection itself is not counted. Nested scopes may overlap; the recurring reports do not sum scopes. An object marked offline may still exist digitally elsewhere or be accessible on site.

## Changes

The most recent successful observation is the reference for comparison (or the manually transcribed baseline for the first run). Changes in aggregate counts are reported absolutely and relatively; zero previous values yield undefined relative change, and coverage differences are percentage points. Newly configured scopes lack a previous comparison. The first run cannot identify changed records because the baseline lacks raw Minimap responses. Subsequent comparisons match exact URI strings within the same configured scope, independent of result order.

| Event | Interpretation |
|---|---|
| `NEW_IN_SCOPE` | URI absent from previous scope, present now; not necessarily new to RAC. |
| `MISSING_FROM_SCOPE` | URI absent now; not proof of deletion. |
| `BECAME_ONLINE` | Existing URI changed from false to true. |
| `NO_LONGER_ONLINE` | Existing URI changed from true to false. |
| `TITLE_CHANGED` | Exact Minimap title string changed. |

Changes include collections as well as objects and may overlap across monitored scopes. Changes in index position alone are not events. These observations are not evidence of digitization dates, motives or takedowns. The Minimap does not expose all metadata fields or file versions. The monitor therefore makes no claims about changes to full descriptions, PDFs, OCR or physical holdings. The global count may change without any changes in monitored scopes.

## Request policy

Use only public documented endpoints. Version 0.2.0 retains `Invoke-WebRequest` with standard headers, no custom identity headers, no redirects and no built-in retries. HTTP 403 stops immediately; no alternative client is tried. Non-200 responses normally produce a bounded diagnostic preview and allowlisted response headers. A malformed Retry-After on a retryable response stops the run. The configured timeout applies to connection and individual read operations, not a total response deadline. One request at a time; a delay before each attempt. Temporary HTTP 408/429/500/502/503/504 and transport failures may be retried with exponential backoff; honor Retry-After or stop when the configured wait budget would be exceeded. Other HTTP failures, parse errors and schema failures stop the run. No retry loop to bypass access restrictions. No PDF downloads. Respect RAC access conditions and rights, and revise the frequency if the service requests it.

## Sources

- [RAC API guide](https://docs.rockarch.org/argo-docs/use-api/)
- [Argo implementation (FacetView and CollectionViewSet)](https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/views.py)
- [RAC takedown policy](https://docs.rockarch.org/takedown-policy/)
- [GitHub schedule and workflow_dispatch](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [GitHub token permissions](https://docs.github.com/en/actions/concepts/security/github_token)
- [Manual baseline](../reports/2026/2026-12-17_RAC_Monitor_baseline.md)

The linked implementation may evolve; the monitor deliberately fails on incompatible response structures. The 2026-12-17 baseline is a transcription of supplied console output, not raw data. All later observations should be clearly distinguished from it.

## Extended statistics (v0.2.0)

The six `objects?limit=1` queries return ordinary paginated counts. A result at or above 10,000 is a potentially capped lower-bound observation, not an exact total; deltas are not calculated if either count is potentially capped. Counts below that threshold are reported values, not independently verified totals. The four `genre` filters are not assumed to be mutually exclusive or exhaustive.

For configured `online_scopes`, `/collections/{id}/minimap?online=true` reports all descendants (`total`) and returned online descendants (`total_hits`). Require `hits.length == total_hits <= total`, unique case-sensitive recognized URIs, string titles and Boolean true online values. The control compares both counts and the online URI sets of the filtered and full RG 12 responses during the same run. A mismatch may be caused by live index changes and aborts publication. For large filtered scopes, the online share is online descendants / all descendants; the number of offline archival objects and the object-only denominator are unknown. Nested scopes must not be added. No inference of total unique records, PDFs, digitization dates or physical holdings is made.

Filtered scope events are kept separately in `online_scope_changes.json`:

| Event | Interpretation |
|---|---|
| `ENTERED_ONLINE_SET` | URI present in the current filtered response, absent in the previous one. |
| `LEFT_ONLINE_SET` | URI absent from the current filtered response, present in the previous one. |
| `ONLINE_TITLE_CHANGED` | Title changed for an URI present in both filtered responses. |

Membership alone does not distinguish an online-status change, addition/removal of a catalogue record, scope move, or other index change. Do not equate absence with deletion or entry with new digitization. Comparisons are against the immediately preceding successful production run; scopes without a comparable prior snapshot are excluded. The first v0.2.0 production run has no prior production filtered inventory. Preview artifacts are intentionally not silently imported. The schema remains additive and older v0.1.1 summaries continue to provide full-scope and global comparisons.
