# RAC bulk metadata preview (v0.2.2f)

Manual read-only GitHub workflow. Source: public CC0 metadata at
<https://github.com/RockefellerArchiveCenter/data>, pinned commit
`70e53b6748e7b206585fa25be6c5be265ff9cb5d` (the same version as the previous
METS and EAD previews). No direct RAC API, PDF, manifest or historical file-link
requests. No publication or changes to the monthly monitor.

## Run

Run **RAC Bulk Metadata Analysis (preview)** with `include_ead` false initially.
After inspecting the artifact, run with `include_ead` true to add the complete
EAD census and identifier crosswalk. This second variant fetches METS again;
there is no automatic persistent Git cache yet. Only the pinned revision is
supported; a later commit requires a new verified tree inventory and counts.

| Scope | Expected XML files | Expected XML bytes |
|---|---:|---:|
| METS | 23,106 | 96,497,178 |
| EAD (optional) | 1,250 | 444,055,453 |
| Combined | 24,356 | 540,552,631 |

These are uncompressed XML bytes from the previous observed Git trees, not
network transfer volume or digital asset sizes. The acquisition uses shallow
fetch with `--filter=blob:none` and sparse checkout of selected directories.
Git may fetch auxiliary metadata needed for checkout. No intentional full
clone fallback. The workflow stops on Git errors, known filter-unsupported
warnings, mismatched tree/commit, unsafe file types, mismatched blob hash,
file count or XML byte sum. The runner has a 45-minute job timeout. Actual
remote transfer and GitHub runner performance are not yet tested. Disk pack
size is measured separately; it is not network throughput. The source checkout
is temporary and is not included in the output artifact.

## Output

* `git-inventory.json`, `git-operations.jsonl`: pinned trees and Git command timings.
* `mets-observations.jsonl`: each original path, Git blob SHA, XML SHA-256, size,
  file fields, PREMIS, stored locations, structMaps, and crosswalk identifiers
  (or explicit reason identity could not be extracted).
* `mets-parse-cache.sqlite`: observations keyed by Git blob and parser fingerprint.
* `referenced-finding-aids.json`: distinct component IDs grouped by finding aid.
* Optional `ead-counts.json`, `ead-matched-components.jsonl`,
  `crosswalk-status.jsonl`: component counts by level, matched component and
  ancestor context including container signatures, and exact/ambiguous/missing
  METS/EAD matches. Only matched component details are kept, not a complete EAD
  search index yet.
* `parse-errors.json`, `summary.json`, `report.md`, dated SVG and
  `artifact-sha256.json`: observed results and output-file checksums.

An XML parse failure is retained, reported and causes a nonzero exit; the
artifact still uploads. Missing/ambiguous identifiers are a research outcome,
not silently promoted to an exact match. EAD count includes hierarchy; file/item
counts are not validated DIMES object counts. Missing from METS is not proof
of no digitization. No title-only DIMES matching is attempted by this module.
PREMIS and METS file sizes are exported values, not verified public PDF lengths.
Structure maps are not scan page counts. No PDF bytes are read.

## Local cache reuse

`--reuse-cache /path/to/mets-parse-cache.sqlite` optionally reuses observations
from a trusted earlier artifact (verify its SHA-256 against its manifest first).
The cache has a parser fingerprint (this script and the two imported parsers);
changed parser versions are rejected, and Git blob identity is checked again for
every source file. Cache reuse saves parsing, not transfer in this preview.
Automatic incremental fetching and persistent runner cache are deferred until
the full remote acquisition is validated. Cache and SQLite integrity checks do
not authenticate third-party artifacts. The existing corrected
`measure_mets_metadata.py` and `measure_ead_crosswalk.py` are required.

## Tests

`python3 -m unittest discover -s tests -p test_bulk_metadata.py`

Tests run locally without network, including a real partial Git fetch from a
local synthetic repository with filter support enabled. The full remote
GitHub acquisition is the integration test. The existing 16 METS and four EAD
originals from earlier preview artifacts were also processed locally (16 exact
component matches, 28,351 EAD components, 27,510 file/item components).

## Fix 1: findings from run 50291220118

The full checkout succeeded, but 44 finding aid header identities did not
match their file names and two documents failed XML syntax checks. Accept
only the same FA identifier with a missing `.xml` or a comma instead of a dot;
for EAD a non-exact header must also be corroborated by the root `unitid`.
Original header/identifier values are retained. The METS local ID total is
counted independently from complete crosswalk identities. Missing crosswalks
are subdivided into absent finding aid, unparsed finding aid and missing
component. Original failed EAD XML is included with its hashes in `failed-ead/`.
No automatic repair of malformed XML, no relaxed parsing, no source changes.
An incomplete census still exits 1 and must not be published as complete.
The parser fingerprint changes; do not reuse an old cache with this fix.

## Reviewed exceptions and derived XML (run 50294387164)

Fourteen EAD headers have reviewed exceptions tied to exact source Git blobs,
raw header text/URL, root unitid and typed ArchivesSpace resource URI. They
are not global aliases and do not authorize any future changed blob. Header
conflicts (including FA358/FA2358) remain recorded as source observations.
Two syntactically invalid EAD files have exact, blob-gated markup repairs:
FA1394 removes an unmatched `</extref>`; FA657 inserts four missing paragraph
tags. No text or archival identifiers are edited. Strict XML reparse is
required; XSD validity is not asserted. `ead-repairs.json` records exact edits
and source/derived SHA-256, with both copies under `repaired-ead/`. EAD counts
and matched components record original vs derived status; counts from repairs
are separately reported. `complete_with_documented_repairs` (exit 0) means
all files processed, including explicitly disclosed derived copies, not that
the originals are valid. Unexpected errors still exit 1. No RAC service
requests; original checkout is never modified. The cache fingerprint changes.
