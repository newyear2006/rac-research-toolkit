# RAC Research Toolkit roadmap

Status as of 2026-12-18; independent research project.

| Version / module | Status |
|---|---|
| v0.1.0–0.1.1 monitor, API compatibility | Validated |
| v0.2.0 extended statistics | Validated |
| v0.2.1 global monitor and RF hierarchy | Productive manual integration run; 23,902 online records numerically reconciled (23,899 objects, 3 collections) |
| Global change detection and schedule | Implemented; follow-up production comparison and first scheduled run pending |
| v0.2.2 parallel probe | Serial and two-worker small live test passed; actual HTTP overlap not observed; allowed higher rates unknown |
| v0.2.2a visual reports | Implemented; local Python tests; GitHub validation pending |
| v0.2.2b batch metadata | Bounded preview implemented; live validation pending |
| v0.2.2c digital assets | Planned: file link inventory, manifest canvas counts, PDF HEAD metadata, persistent incremental cache |
| v0.2.3 catalogue statistics | Planned: exact object counts, improved dates |
| v0.3.0 Archive Explorer | Planned: GitHub Pages and live API, local index |
| v0.4.0 Citation Resolver | Planned: local book citation extraction, online/offline archival matches |
| v0.5.0 Historical Source Discovery | Planned: contextual source retrieval, local text extraction and verification |
| v0.6.0 research knowledge graph | Long-term possibility |

See `docs/visual-reporting.md` and `docs/batch-metadata-preview.md`. Full PDF contents and personal research books are not committed by default. Published SVG assets use dated immutable paths and checksums for reproducibility and external citation. The monitor continues to store raw metadata and dated reports. No bypassing access limits; prefer caching and low-load bulk metadata alternatives.
