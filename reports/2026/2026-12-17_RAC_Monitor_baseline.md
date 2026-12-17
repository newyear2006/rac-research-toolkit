# RAC Archive Monitor — 2026-12-17 (manual baseline)

Independent research project; not an official RAC report.

This report is a transcription of the researcher's successful PowerShell console measurements, not an automated workflow run. The facet timestamp was not retained. The collection measurements took place between 15:54:05 and 15:54:36 UTC. Original API response files are not included. The [structured baseline](../../data/baseline/2026-12-17.json) is available for aggregate comparisons only.

## Global catalogue indicators

| Indicator | Count |
|---|---:|
| Records marked online | 23,902 |
| Format: documents | 675,413 |
| Format: photographs | 33,360 |
| Format: moving image | 5,230 |
| Format: audio | 4,257 |
| Sum of returned format buckets | 718,260 |

Returned date extrema (unvalidated): min = 1004; max = 2974. The sum of format buckets is not an archive-wide object denominator. No global coverage ratio is calculated.

## Collection coverage

| Collection | Descendants | Objects | Collections | Online objects | Offline objects | Coverage |
|---|---:|---:|---:|---:|---:|---:|
| [RG 12 - Officers' Diaries](https://dimes.rockarch.org/collections/iqYdKDR7vDiPyXDWrD9R9C) | 3,092 | 2,773 | 319 | 1,980 | 793 | 71.4028% |
| [Cox and Reece Investigations, 1952-1954](https://dimes.rockarch.org/collections/PLKRUEwmSxoyJhnPuDtj28) | 1,289 | 1,283 | 6 | 2 | 1,281 | 0.1559% |
| [RG 16 - Minutes, Officers' Actions and Annual Reports](https://dimes.rockarch.org/collections/JFbFudGLtoTnc2YhTiTPtt) | 380 | 365 | 15 | 0 | 365 | 0.0000% |
| [RG 3 - Administration, Program and Policy](https://dimes.rockarch.org/collections/evWGvn4x3pcncmFBPmGxnS) | 3,234 | 3,136 | 98 | 74 | 3,062 | 2.3597% |

All four reported Minimap consistency checks passed. There were no unknown types or online statuses. The sums of these four scopes are 7,995 descendants, 7,557 objects and 2,056 online objects; the aggregate coverage is 27.2066%. Counts are not an independent guarantee of catalogue completeness. No collection was marked online in these four scopes.

## Technical reference observations (not scheduled probes)

Joel Colton, 1978 — [DIMES object](https://dimes.rockarch.org/objects/WXQSqEjuAcafiT7cmDXXhQ). ArchivesSpace identifier: `/repositories/2/archival_objects/361709`.

- HEAD returned HTTP 200 on 2026-12-17 (server Date 15:46:14 UTC).
- Content-Type: application/pdf; Content-Length: 141950081 bytes.
- ETag: `"13489e041b68a1d7cf2bf0ed62620292-17"` (not a whole-file checksum).
- Last-Modified: 2020-12-25 23:45:43 UTC; Amazon S3 / CloudFront headers.
- 151 IIIF Canvases according to previous manifest examination; not independently counted PDF pages.
- Colton control collection: 8/8 objects marked online, 1,480 reported Canvases over eight manifests.
- A RAC PDF was reported searchable by the researcher; programmatic text extraction and OCR quality remain unverified.

See the [methodology](../../docs/methodology.md).
