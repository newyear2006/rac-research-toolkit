# Visual Archive Explorer — v0.3.1a preview

## Research workflow

1. Open a local catalogue in the browser application as usual.
2. Search or choose **Findbücher anzeigen** without entering a search term. Direct children, siblings and imported lists are also valid starting populations.
3. Select **Visual Explorer** in the top navigation; the chart area is open by default and has its own **Findbücher für Visual Explorer laden** button.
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
- Browser CI now includes the layout tests and checks chart interaction, table filtering and empty state with the synthetic catalogue, plus chart interaction and cached-module presence after an offline restart on required Chromium and Firefox paths. Workflow results below confirm this scope.
- Full Chromium catalogue CI passed; native Safari, full Firefox/macOS, real mobile devices, assistive technology, controlled two-version PWA updates and larger real-world chart populations remain unverified.

Run the existing [Browser Integration Tests workflow](https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml). Inspect the browser diagnostics, fixture/offline results and screenshots where produced. Required browser CI checks have passed. Production Pages deployment remains a separate maintainer-triggered workflow, followed by practical acceptance.

## Browser CI evidence — 2026-12-19

- Integration run [50512331862](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50512331862): Chromium and Firefox fixtures passed including offline visualization; macOS WebKit fixture passed; Linux WebKit reported the known missing OPFS API.
- Full catalogue run [50513792816](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50513792816): all three supplied result JSON files report `passed` (Chromium full and fixture, Firefox fixture); both ZIP CRC checks passed. Tested toolkit commit `3c218c93c7fbbb54fab20afae8c29c9d24d5eb42`. All three report offline visualization, saved selection restoration, 27 cached shell assets and zero catalogue download requests during offline checks. Fixture version switching passed; full-catalogue version switching was not tested.
- Full Chromium: 683,644 descriptions, 1,219,403,776 bytes, integrity and foreign keys OK, native read-only and FTS5 enabled. Reference parent Minutes and Reports has 13 direct children. The full-catalogue visual check used one visible row and confirmed synchronized selection and hover detail, not a stress test. Initial local ZIP install and validation: 22,409 ms; reopen: 7,147 ms, no new download or full hash recomputation.
- The tested build still reported diagnostic label `0.3.0f`; this follow-up changes the label to `0.3.1a` without changing visualization logic. Production build and practical acceptance remain pending.

## Practical acceptance feedback and UX correction — 2026-12-19

Production deployment run `50516760260` (commit `8e7889c12890965f550107ba2cdc0bedeb2eeecc`) was confirmed by the supplied browser and Pages/CORS artifacts. The maintainer could not locate the visual explorer or determine the active PWA version; practical acceptance is **open**, not passed. The UX follow-up uses label `0.3.1a.1` and displays the running software version and cached build commit in the header, plus a separate network-only comparison with the published build. Offline/unreachable states do not claim freshness. Existing service-worker activation rules remain unchanged: close all app windows and tabs when an update is waiting, then reopen. Do not clear site data or reinstall the catalogue. The catalogue readiness indicator is green only when the verified database is open and research controls are enabled. All static diagnostic text panels and dynamic technical detail panels have an explicit copy action (exact displayed text; manual-selection fallback if clipboard access is denied). No new catalogue schema, storage migration or visualization algorithm is introduced. CI and practical acceptance of this correction are pending.

The UX correction CI run 50519421221 failed in both required fixture browsers at the published-build status assertion, despite successful catalogue import and a visible green readiness indicator. A follow-up corrects the transient first-install/waiting status and recomputes the display on lifecycle changes; see [validation](validation-2026-12-19.md). The software label remains `0.3.1a.1`; build identity distinguishes the corrected build. Browser and practical acceptance are still open.

Maintainer clarification for v0.3.1b: the Visual Explorer is a standalone research entry point. Opening it with a ready catalogue starts at the archive root without a prior search, table population or extra load button. Use on-demand read-only SQLite hierarchy queries, explicit count measures, breadcrumbs and a root return action; preserve hierarchy position across chart types. The existing loaded-result visualization remains a separate use case. This is a requirement, not a feature implemented by the UX follow-up.

## Standalone archive browsing — v0.3.1b preview

The maintainer accepted the v0.3.1a.1 UX correction after deployment run 50520583443 (build `de54e46`). The standalone **Visual Explorer** navigation entry now leads to a separate section. When a verified catalogue opens, including an offline reopen, the root view loads automatically without a query or table rows. Root shows all catalogue finding aids. Click a shape, or select a node and choose **Eintrag öffnen**, to query direct children; use the breadcrumbs or **Zum Archiv-Root** to go back. Switching charts preserves the current level. A leaf has no child chart; its title, finding aid and level are shown. Search-result charts remain independent and do not modify this path.

Each shape is weighted by its subtree description count including the node itself. At root the published one-resource-per-finding-aid schema allows an indexed count of nodes by aid; deeper levels follow parent_id with a recursive CTE from each direct child. Root totals describe the complete catalogue, while below root the chart total excludes the opened parent itself. Only aggregate counts and direct child identities are returned to the browser. The catalogue is read-only and no network request or schema/storage migration is needed. This first v0.3.1b increment does not implement METS-weighted or search-match measures, full record actions, or a full-archive stress benchmark.

Local tests: 44 Node tests passed using the SQLite-WASM vendor from the supplied built site, including exact hierarchy counts, invalid IDs and leaf behavior; Chromium DOM smoke with simulated RPC results passed root, drill-down, chart switch, selector, breadcrumb, root return and reset. The real local browser test was blocked before application loading by the environment (ERR_BLOCKED_BY_ADMINISTRATOR). CI checks now cover automatic root before any search, complete root counts, drill-down, root return, and offline restart. Required browser/full-catalogue CI and deployment remain pending.
