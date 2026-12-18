# Collection Discovery — v0.2.1 preview

Requires the working v0.2.0 monitor (existing `RacApi.psm1`, configuration and tests). Add the three files without replacing any existing files. Run **RAC Collection Discovery (preview)** manually. No scheduled execution or write-back. Locally run `pwsh -NoProfile -File ./scripts/Measure-CollectionDiscovery.ps1`.

## Measurements

- Global online facet before and after the RF inventory.
- Filtered RF Minimap, and direct children from one page of `/children?limit=100` (fail closed if incomplete). The previously observed 28 direct children give at most 33 logical requests including the search probe; additional temporary-error retries follow existing configuration. The hard cap is 100 direct children. Requests are sequential with at least five seconds between attempts.
- Filtered Minimap per direct child collection. Compare case-sensitive sets against the RF parent. Include any directly online child itself separately; Minimap covers descendants only. Record missing, extra and overlapping URIs. The union is not a sum of scope counts. The API does not provide an atomic snapshot, and matching counters do not independently prove completeness.
- One experimental `/search?online=true&limit=50` request, last. Preserve returned group identifiers, counts, and pagination information without interpreting them as object totals or assuming bare identifiers are collection IDs. Argo groups results by `group.identifier` and uses a cardinality aggregation; group hit counts may be null when no text query was provided. The probe does not fetch another page or automatically query discovered groups. If this endpoint fails, the workflow fails but retains the RF results and diagnostics. Do not retry a 403 with other clients.

No PDF, IIIF or EAD downloads. No archive-wide unique object denominator is inferred. The difference between the global online facet and the RF online set is not an independently identified object list. Search discovery and RF breakdown are experimental until validated.

## Outputs

`.monitor-work/discovery-<UTC>/`: `summary.json`, `report.md`, raw responses, `requests.jsonl` with SHA-256, and any HTTP diagnostics. The report is also appended to the Actions run summary. On discrepancies the report lists counts and the JSON lists the actual URIs. A completed run does not mean reconciliation passed: inspect `reconciliation.matched` separately. Artifacts expire after 30 days; download for review.

## Sources

- https://docs.rockarch.org/argo-docs/use-api/
- https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/views.py
- https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/serializers.py
- https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/pagination.py
