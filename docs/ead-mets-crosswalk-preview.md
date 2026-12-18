# EAD/METS Crosswalk Discovery (v0.2.2e)

Manual preview; no changes to the production monitor. No direct requests to RAC API, IIIF, or historical storage services. No PDFs or images downloaded.

## Fixed input and provenance

- Public RAC metadata repository: https://github.com/RockefellerArchiveCenter/data/tree/70e53b6748e7b206585fa25be6c5be265ff9cb5d (CC0, EAD2002/METS).
- `data/reference/mets-crosswalk-sample.json` contains the exact bytes (base64) of the 16 XML documents from `rac-mets-discovery-50285300069-1.zip`, verified against their original Git blob IDs and SHA-256 values, and the commit/root/EAD tree identifiers extracted from the original responses. It is not a new export. All 19 logged raw response digests were checked when preparing this reference. The entire reference is pinned by SHA-256 in the script.
- The comparison uses the already committed productive DIMES index `data/snapshots/2026-12-18_090215328_UTC/global/online-inventory.json`. It is read locally; its SHA-256 and recorded observation time are included in output. `--index PATH` permits an explicitly selected alternative reconciled inventory when running locally. The inventory and export represent different observation times. No live DIMES verification is attempted.

## Run

Run **RAC EAD METS Crosswalk (preview)** manually in GitHub Actions, with no inputs. The workflow runs offline tests first, then makes at most five sequential GitHub REST API requests: the pinned EAD tree and four blobs (`FA057.xml`, `FA058.xml`, `FA386a.xml`, `FA426.xml`). One second minimum pause after each request. No retries or redirects; stops on HTTP errors or identity/integrity errors. GitHub token is read-only and not written to logs. Blob limit 16 MiB per XML; JSON response limit 24 MiB. No full repository clone. XML DTD/entity declarations rejected; no external resources resolved.

For local execution from repository root:

```powershell
python -m unittest discover -s tests -p test_ead_crosswalk.py
python scripts/measure_ead_crosswalk.py --out ead-crosswalk-local
```

Use a new output directory each run. A failed run keeps diagnostic files and exits nonzero. `complete` means the planned retrieval and analysis finished; it does not mean all links were established.

## Evidence levels

1. Match the literal MODS component identifier to exactly one EAD `c` or `cNN` element ID in the explicitly referenced finding aid. Missing/duplicate matches remain unresolved/ambiguous; case sensitive. Extract its own `did` title, dates, typed `aspace_uri`, containers (including their IDs/parent references), and ancestor descriptions separately; never silently inherit a box or folder from an unrelated descendant.
2. Record own `did` digital object links, without fetching them. Only explicit DIMES object/collection links that also occur in the local online inventory are treated as explicit link evidence. Even these are evidence of an EAD-to-DIMES reference, not proof of byte-identical digital files. No derivation of DIMES IDs from UUID or component ID is assumed.
3. For each METS row, compare exact METS digital title, MODS component title and (when uniquely matched) EAD title to inventory titles. Preserve all candidates, including their scope URIs. Even a unique title match is a candidate only, never a verified ID mapping. No fuzzy matching or scope guessing. A record absent from the observed online index may still exist in the full catalogue.

## Outputs

- `ead-tree.json`, `FA*.xml`, `FA*.xml.blob.json`: original GitHub responses and verified XML bytes.
- `requests.jsonl`: UTC intervals, status, response SHA-256, sizes; no authorization headers.
- `ead-observations.json`: component counts, matched descriptions and source hashes.
- `crosswalk.json`: row-level METS evidence, EAD match status, hierarchy, container labels and DIMES candidates.
- `summary.json`, `report.md`, `crosswalk-evidence.svg`: counts, status and provenance. The preview SVG is not published automatically; its SHA-256 is recorded. Any future publication should use a dated immutable path and commit permalink.

The 16 METS records are a deterministic exploratory sample, not a representative sample of all RAC digital objects. An exact crosswalk to the current DIMES catalogue requires additional independent evidence such as corresponding source identifiers in DIMES detail records or documented identifier generation. PDF HEAD remains paused after HTTP 403; the EAD/METS export is a separate public metadata source, not a way to retrieve restricted file contents.
