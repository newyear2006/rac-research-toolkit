# RAC Research Toolkit roadmap

Status as of 2026-12-18; independent research project.

| Version / module | Status |
|---|---|
| v0.1.0–0.1.1 monitor, API compatibility | Validated |
| v0.2.0 extended statistics | Validated |
| v0.2.1 global monitor and RF hierarchy | Productive manual integration run; 23,902 online records numerically reconciled (23,899 objects, 3 collections) |
| Global change detection and schedule | Implemented; follow-up production comparison and first scheduled run pending |
| v0.2.2 parallel probe | Serial and two-worker small live test passed; actual HTTP overlap not observed; allowed higher rates unknown |
| v0.2.2a visual reports | Validated: 20 SVGs across three automated reports; publication successful |
| v0.2.2b batch metadata | Seven-request live preview passed; Colton pagination and file links validated; Children online filter not reliable in RG 12 test |
| v0.2.2c digital assets | Colton HEAD preview received HTTP 403 twice; stopped; manifest GET not yet tested; diagnostics validated; persistent incremental cache planned |
| v0.2.2d METS metadata discovery | GitHub preview validated after namespace fix: 23,106 METS files inventoried; 16/16 parsed; technical sizes sparse in sample |
| v0.2.2e EAD/METS crosswalk | Validated: 16/16 exact component and ArchivesSpace matches; DIMES title-only candidates remain unverified |
| v0.2.2f bulk metadata analysis and cache | Preview implemented: pinned sparse Git acquisition, full METS census, optional full EAD census and crosswalk, reusable parsed-blob cache. Local tests passed; remote integration and automatic incremental transfer pending |
| v0.2.3 catalogue statistics | Planned: exact object counts, improved dates |
| v0.3.0 Archive Explorer | Planned: GitHub Pages and live API, local index |
| v0.4.0 Citation Resolver | Planned: local book citation extraction, online/offline archival matches |
| v0.4.1 Digitization Request Assistant | Planned: identify non-online archival units, verify access and signatures, prepare and prioritize requests locally; manual RACcess submission, no automatic ordering |
| v0.5.0 Historical Source Discovery | Planned: contextual source retrieval, local text extraction and verification |
| v0.6.0 research knowledge graph | Long-term possibility |

See `docs/visual-reporting.md`, `docs/batch-metadata-preview.md` and `docs/digital-asset-inventory-preview.md`, `docs/mets-metadata-preview.md`, and `docs/ead-mets-crosswalk-preview.md`. Full PDF contents and personal research books are not committed by default. Published SVG assets use dated immutable paths and checksums for reproducibility and external citation. The monitor continues to store raw metadata and dated reports. No bypassing access limits; prefer caching and low-load bulk metadata alternatives.

See `docs/bulk-metadata-preview.md`. Personal digitization lists, request history, unpublished book excerpts and private PDFs remain local. Online status is not proof of digitization or access eligibility.
