# Visual Archive Explorer — v0.3.1a preview

## Research workflow

1. Open a local catalogue in the browser application as usual.
2. Search or choose **Findbücher anzeigen** without entering a search term. Direct children, siblings and imported lists are also valid starting populations.
3. Expand **Visuelle Ansicht – Treemap / Sunburst** above the existing results table.
4. Hover over a shape to see its complete name and count; click or tap to retain a selection. The native selection field provides keyboard access to every group and record, including very small shapes. Switch charts without losing the selection. Native SVG titles are retained.
5. The existing table filter also filters the charts. Empty results show an explicit empty state. A fresh query, new row population or catalogue reset clears the visual selection; filtering clears it if its node is no longer visible. Loading more children extends the population. Chart selection is separate from the research list.

## Population, identities and layout

The unit is **one unique loaded catalogue description**, restricted to the currently visible table rows, never all RAC holdings or all matching records. The existing page and search limits apply (finding aids: at most 1,000 loaded; direct children: paginated). Group by exact `aid`; use a resource title only if that resource is present in the visible rows, otherwise show the exact finding aid ID. Each record is a leaf with its original catalogue node ID and full title. A group is not an EAD ancestor; a resource row still counts once as a leaf. Counts are not digitization rates, METS totals or live DIMES counts.

Treemap uses the longest-side binary partition from the monitor as an algorithmic starting point, with proportional group and leaf rectangles. The Sunburst uses separate inner (finding aid) and outer (record) rings with the same angular shares. The native selector also provides access to group outlines and very small nodes. Selection keys are shared between the views but are not persisted across catalogue resets. The source remains the existing explorer results; no new SQL queries, catalogue schema, network calls, dependencies or private storage formats are introduced. The built PWA automatically includes both new modules in its hashed shell; the historic monitor SVGs are untouched.

## Scope and next steps

This is the visualization foundation, not complete dynamic archive browsing. v0.3.1b will query the local read-only SQLite hierarchy on demand with breadcrumbs and explicit measures. v0.3.1c will connect chart nodes to research actions and expand keyboard/touch navigation. The existing table and detail functions remain available throughout. No production Pages deployment is implied by implementing or testing this preview.

## Validation — 2026-12-19

- Maintainer confirmed the previous v4 local integrity repair: four historical inputs verified, two exact CRLF restorations. Reporting artifacts 50491922651 and 50506427716 were byte-identical (117 files); monitor v4 remains closed.
- Development environment: 27 Node tests passed (seven new layout tests plus 20 existing core tests). Four existing PWA generator tests passed. Local Chromium DOM smoke with simulated catalogue rows passed chart switching, hover/click, shared selection, filtering and empty state, native keyboard selection, reset and emulated touch. This is not a real WASM/OPFS or deployed Pages test.
- Browser CI now includes the layout tests and checks chart interaction, table filtering and empty state with the synthetic catalogue, plus chart interaction and cached-module presence after an offline restart on required Chromium and Firefox paths. Actual workflow results are pending.
- Full catalogue, native Safari, real mobile devices, assistive technology and controlled two-version PWA updates are not validated by this change.

Run the existing [Browser Integration Tests workflow](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml). Inspect the browser diagnostics, fixture/offline results and screenshots where produced. Do not deploy production Pages until the required checks pass and the maintainer approves deployment.
