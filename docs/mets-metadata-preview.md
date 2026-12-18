# METS Metadata Discovery (v0.2.2d preview)

## Purpose and scope

Inspect the public CC0 metadata export at https://github.com/RockefellerArchiveCenter/data (branch `base`). No requests to DIMES, IIIF, PDF endpoints or URLs embedded in XML are made. This is a separate metadata source, not a way to circumvent an HTTP access denial. The previous digital-asset live preview remains paused until RAC clarifies supported access.

The manual workflow uses the GitHub-provided read-only token for GitHub REST API requests. It does not need a personal access token or repository secrets, and does not commit anything. It relies on the existing `data/reference/colton-batch-2026-12-18.json` from v0.2.2c, verified by SHA-256. Run tests before measurement. The test XML is synthetic and not a RAC observation.

## Method

1. Resolve the upstream branch to one commit and root tree.
2. Locate `mets`, enumerate its recursive Git tree, and refuse completeness claims if `truncated` is not false. Count regular XML file paths, unique Git blob IDs and summed XML blob bytes, not digital asset bytes. Write the tree and XML inventory to the artifact.
3. Inspect at most 16 XML paths, each at most 1 MiB. Prefer exact filename stem matches to eight known Colton DIMES IDs, then fill the sample with deterministically spaced paths in lexical order. This is a bounded diagnostic sample, not a random or representative sample. Non-XML paths, oversized files and empty blobs are not selected.
4. Fetch the selected Git blobs by hash, verify size and Git blob identity (hash of `blob <length>\0` plus data), and record independent SHA-256 values. Parse METS v1 XML with Python's standard library; do not resolve DTDs/entities or follow embedded references. Record METS file attributes including SIZE, MIMETYPE, CHECKSUM, CHECKSUMTYPE and CREATED, file group USE, FLocat attributes, structMap and fptr counts, MODS identifiers and literal Colton ID occurrences. No size, page or PDF count is extrapolated from the sample.
5. Store raw GitHub JSON responses, original sample XML, provenance and report. On HTTP errors or truncated trees, stop and retain partial diagnostics. No retries or alternate hosts. A parse error is recorded, other bounded samples may still be inspected, and the final run is not marked fully complete.

Maximum 19 GitHub API calls (three for commit and trees, up to 16 blobs), sequential, with at least one second between requests. A recursive tree response above 32 MiB stops the run. No full clone and no asset downloads.

## Outputs

- `commit.json`, `root-tree.json`, `mets-tree.json`: source commit and tree responses.
- `xml-inventory.json`: complete regular XML path list if the tree was not truncated.
- `sample-NN.blob.json`, `sample-NN.xml`: source blobs and decoded XML.
- `sample-observations.json`: extracted fields and candidate identifiers.
- `requests.jsonl`: UTC request times, HTTP status, selected rate-limit headers, raw response SHA-256 values; no token.
- `summary.json`, `report.md`: result and interpretation limits.

`complete` means the bounded preview finished and its selected samples parsed, not that every XML file was inspected. `completed_with_parse_errors` and `partial` are diagnostic outcomes and exit nonzero. The workflow uploads any available output even on failure. Download `rac-mets-discovery-<run>-<attempt>.zip` for evaluation.

## Interpretation and follow-up

A METS document may describe a different unit from a DIMES archival object, multiple file versions, or non-PDF content. A Git blob's size/hash is that of the XML, not an asset. Even if SIZE and CHECKSUM exist, establish which file version they describe before making claims about public PDFs. A structural division is not necessarily a scanned page or IIIF Canvas. Literal ID matches are candidates, not a validated crosswalk; absence of matches in a small sample does not establish absence in the export. Git export dates are not live availability dates. Do not infer access authorization from a metadata link.

If useful metadata is found, the next step is a larger bounded export analysis with a verified identifier crosswalk and a local persistent cache. For publication, use the source commit plus dated immutable SVG assets and SHA-256 manifests when quantitative asset data is validated. The preview intentionally produces no graphical estimate of the whole digital archive.

## Namespace and PREMIS fix (2026-12-18)

The original run 50280854828 retrieved 16 XML samples but rejected their HTTPS METS namespace. The parser now accepts the explicit HTTP and HTTPS namespace variants for METS, MODS and XLink, without network resolution. It additionally records MODS relatedItem relationships and PREMIS objectCharacteristics (including size, format and fixity), preserving the techMD ID for later reconciliation with file AMDID. Empty values are not counted as present. Three original public XML samples from upstream commit `70e53b6748e7b206585fa25be6c5be265ff9cb5d` are regression fixtures. Their source paths are `mets/0001c8b5-3519-43ce-98a4-97aee46445ba.xml`, `mets/88e6a63b-c9b9-4165-94d3-d89c7e95bb40.xml` and `mets/kpHUChYHXsfoZJdomvyajf.xml` respectively (RAC public CC0 metadata). The previous sample can be reanalysed offline; no rerun is needed just to correct the old report. Historical source observations remain unchanged. PREMIS size values describe the exported file metadata, not necessarily the current public PDF. No embedded link is fetched.
