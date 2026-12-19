# Research-first design principles

Adopted direction for v0.4 and later (2026-12-19). These are design requirements, not claims that all UX work is implemented.

| Task | Default experience | Evidence on demand |
|---|---|---|
| Discover | Search by person, topic or signature; clear filters, meaningful result counts, no hidden date defaults | Query parameters and exact catalogue identity |
| Understand | Readable title, date, archive hierarchy, box/folder and access notes | Source XML, EAD/METS identifiers, repair status |
| Collect | Select and review a private list, save explicitly, export | Portable versioned JSON; identity validation |
| Cite | Copy a readable citation or enter a historical reference | Candidate evidence, unresolved parts, stable source links, data version |
| Request | Review candidate records, access conditions and a draft before sending | Verified signature, source citation, access check time and uncertainty |
| Connect | Explore sourced relationships, distinguish fact from hypothesis | Evidence paths, conflicts, references |

## Non-negotiable behavior

- Research and intelligible status come first. Technical JSON, CORS, SHA-256 and runtime details are available in a closed diagnostics panel, not removed. Tests must reveal that panel like a user.
- No inference that missing METS means undigitized or unavailable. Current access needs a separate check; ambiguous matches remain ambiguous. Do not silently normalize uncertain historical citations into a single result.
- Preserve existing data, cache scope and selection format through visual updates; no forced reload while researching. Personal research stays local. Warn before destructive actions and offer export for backup.
- Design for a phone and keyboard as well as a large screen. Use semantic headings, visible focus, labeled controls, understandable errors and text alongside status icons. Avoid relying on color alone. Verify with actual users and assistive technology; do not claim compliance before testing.
- For each feature include at least one real research scenario, a negative/ambiguous case, an offline case where meaningful, and a technical evidence path. Keep deterministic tests and versioned public reference data separate from private research.

## First v0.4 milestone

Start with a human-entered historical citation. Parse the fields without discarding the original text, search the pinned catalogue, show candidate archival records and reasons, let the user confirm or reject a match, and export a reproducible reference. Automated book extraction and live access verification are later stages; do not require them for the initial resolver.
