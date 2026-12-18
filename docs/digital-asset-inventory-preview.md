# Digital Asset Inventory — Colton preview (v0.2.2c)

This manual, read-only workflow measures the eight online diaries of Joel Colton
(1974–1982). It does not update the production monitor, publish a report to the
repository, infer the archive-wide volume, or download PDF or image bodies.

## Reference and scope

`data/reference/colton-batch-2026-12-18.json` is the exact `colton-all.json`
response from `rac-batch-metadata-50273814278-1.zip`, fetched by the prior
Children probe. The accompanying provenance JSON preserves the matching original
request record and archive SHA-256. The script pins the raw response hash,
validates all eight object URIs and both advertised URLs, and rejects other hosts
or paths. It makes no new DIMES API queries. This is a fixed historical cohort,
not a live refresh of all present-day children.

## Run

On GitHub Actions, manually dispatch **RAC Digital Asset Inventory (Colton
preview)** once. No inputs. Do not start it alongside other RAC workflows.
Alternatively, Python 3.10+ from the repository root:

```powershell
python -m unittest discover -s tests -p test_digital_assets.py
python scripts/measure_digital_assets.py --output digital-assets
```

The output directory must not already exist. Only the standard library is needed.
The workflow tests the script offline before the live job.

## Network policy

At most 16 requests, sequentially: HEAD for each PDF and GET for each IIIF
manifest, with a ten-second pause after each completed request before the next.
There is no retry, redirect following, alternate-client fallback, parallel worker,
range GET, image retrieval or full PDF download. Only the advertised, fixed
HTTPS URLs on iiif.rockarch.org are used. JSON content types only for GET;
manifest bodies are limited to 32 MiB. Socket timeout is 30 seconds; job limit
20 minutes. Stop on any non-200, transport error, unexpected content type or
unsupported/ambiguous manifest. Record Retry-After if supplied. No follow-up
requests until a failure is understood and access restrictions respected.

## Outputs

- `reference.json` and `reference.provenance.json`: evidence of advertised URLs.
- `requests.jsonl`: UTC start/end, method, URL, status, selected headers,
  error, SHA-256 of saved evidence files.
- `*-pdf.headers.json`: selected HEAD response headers (normalized JSON,
  not wire capture); `*-manifest.headers.json` and `*-manifest.json`:
  selected headers and exact received unencoded manifest JSON bytes.
- `summary.json`: reusable per-object observation with sizes in bytes, ETags,
  Last-Modified, advertised checksum headers, IIIF version, canvas IDs/order,
  dimensions and their ranges. No persistent cross-run cache yet.
- `report.md`: human-readable results and links to the two SVGs, when complete.
- `assets/<UTC run ID>/v1/`: SVGs for PDF sizes and canvas counts, with source
  and timestamp, and a manifest of SHA-256 digests of the SVGs and summary.
  A fresh output directory prevents overwriting earlier local observations.
  Publication and stable GitHub commit links will be a subsequent integration.

`complete` requires all eight valid PDF HEAD responses with known positive
lengths and all eight parsed manifests. Otherwise `partial` is reported, the
exit code is nonzero and the workflow still uploads available diagnostics.
Partial totals are not full cohort totals; unknown sizes are not assumed zero.
No SVGs for partial runs. If the manifest IDs differ from the requested URLs,
review the response instead of assuming equivalence.

## Interpretation

A successful HEAD describes the advertised representation, not a verified PDF
body or successful complete GET. ETags are opaque, not PDF SHA-256 checksums.
Canvas counts are presentation views, not necessarily PDF pages, physical
sheets or scanned images; dimensions are canvas dimensions, not necessarily
source image pixels. v3 Manifests and unambiguous single-sequence v2 Manifests
are supported. Duplicate canvas IDs within a manifest are rejected; global
unique IDs are reported separately from the sum of per-manifest counts.
Neither PDF text searchability nor OCR quality is established. The prior
observation of 1,480 Colton canvases is a comparison point, not a forced result.

References: https://iiif.io/api/presentation/3.0/ and
https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/HEAD.

Next: assess the actual results, then consider a bounded resumable cache with
per-asset timestamps and conditional requests, and evaluate bundled public METS
metadata before scaling. No higher request rate is assumed permissible.

## Incident 2026-12-18 (run 50277959929)

The first HEAD request to the advertised 1974 diary PDF returned HTTP 403
from CloudFront. No other request was made. Neither the reason for the denial
nor the accessibility of manifests from the runner is established. Do not
repeat this live workflow or vary clients, methods, headers or network origin
in response to the denial. Seek RAC clarification before resuming the live
measurement. The public EAD/METS metadata export is a separate, documented
source that can be assessed without accessing the denied PDF endpoint.

The diagnostic patch logs the failed method, URL and error to stderr, and
explicitly labels totals unknown when there are no observations. The network
policy is unchanged. To test the patch without RAC traffic, run only the
unittest command above; all HTTP requests in those tests are mocked.
