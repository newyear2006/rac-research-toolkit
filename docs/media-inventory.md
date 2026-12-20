# METS media inventory (v0.3.3f.1)

The local catalogue contains digital-object identities and associations, not a current media availability register. The first step inventories explicit addresses in the same historical public METS export from which the V1 and V2 catalogues were built. It does not infer a live media URL from a digital ID or replace historical hosts.

## Run and evidence

Manually run [03 Data – METS Media Inventory](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/catalogue-media-inventory.yml) on `main`, no inputs. Uses the existing verified sparse Git acquisition (`measure_bulk_metadata.py`): commit `70e53b6748e7b206585fa25be6c5be265ff9cb5d`, tree `4261f4fb5f83837f059bea4b9b398e00526cbcdc`, 23,106 XML files, 96,497,178 expected XML bytes. The Git transfer is metadata only; no full database download or rebuilding. Verify each Git blob; additionally record SHA-256 for each original XML. A wrong tree, blob or total byte count must not yield a complete inventory. Malformed files are counted and recorded; the job fails on incomplete coverage. No source bytes are modified.

- `rac-media-inventory-<run>-<attempt>`: compact summary JSON, Markdown, artifact hash map and Git operation log. Upload this to the assistant for review.
- `rac-media-register-<run>-<attempt>`: full evidence, including `media-records.jsonl` (one entry per pinned METS path/blob), `git-inventory.json` and the compact summary. Retain at GitHub initially, 30 days. Join to catalogue `digital_objects.path` and `blob` in a later validated step; MODS identity alone is not evidence of an exact node match.

The Markdown is also written to the workflow summary. Neither artifact is published as a data release or committed to the repository.

## Interpretation

Each METS `FLocat` occurrence is classified from the literal address and declared MIME type (not from content): PDF, image, audio, video, IIIF manifest (metadata, not a media file), or unknown. Both METS and XLink namespace variants are supported; DTD/entities rejected. Distinguish direct fileSec/fileGrp/file locations from other placements, since the current PWA resolver uses direct locations. Record file ID, group USE and original MIME. Counts are given by type, host, transport and policy, both as occurrences and as distinct METS files. Literal address hashes deduplicate repeated addresses (except conflicting/absent hrefs); they do not prove that distinct addresses refer to distinct documents. Type counts can overlap. Explicit supported HTTPS IIIF candidates are counted separately from historical Storage/Fedora hosts. These are review categories, not statements that either host is reachable or unavailable. Other hosts, missing, malformed, conflicting and parameterized/credential-bearing addresses are reported separately; unreviewed host addresses and possible credentials/parameters are not copied as launchable URLs into the output. For safe explicit RAC addresses, the original address is retained as metadata evidence, not authorization to fetch.

## Access policy and next stage

No RAC API requests, DNS checks, HEAD/GET of advertised addresses, PDF/image/audio/video downloads, OCR or automatic retries against media servers. The previous direct asset probe remains paused after HTTP 403 (see [historical record](digital-asset-inventory-preview.md)). After reviewing this inventory, separately review the official current metadata/availability interface, access conditions and approved bounded request policy before designing live verification. Explicitly record `not_checked`, unknown, restricted, transport failure, or observed accessibility with date and method. Never replace a storage hostname by guessing. Even a successful metadata or HEAD response is not proof of readable content or OCR coverage. The eventual availability register should be independently versioned, without modifying an immutable catalogue release. A last-confirmed availability filter should preserve ordinary known-link discovery as a separate option.

## Inventory result (20 December 2026)

Run 50641078001 completed with 23,106/23,106 files, zero XML errors, 23,078 historical Fedora/Storage references, 14 explicit IIIF candidates and 23,098 recognized identities. The next stage is the [bounded media identity preview](media-identity-preview.md), not a direct asset probe.
