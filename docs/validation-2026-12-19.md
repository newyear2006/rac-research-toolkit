# Validation checkpoint — 2026-12-19

This dated record describes the supplied test artifacts and public workflow status, not a new data release. Toolkit commit `1c2857883f4361edffa5694037284203e15243c8`.

## Current catalogue

- Release: [catalogue-2026-12-18-v1](https://github.com/newyear2006/rac-research-data/releases/tag/catalogue-2026-12-18-v1)
- Source commit: `70e53b6748e7b206585fa25be6c5be265ff9cb5d`
- Schema 1; 683,644 nodes; SQLite bytes 1,219,403,776; ZIP bytes 212,410,397.
- DB SHA-256: `9cb902b64b99642937a8a045ef7a4ede6ce36f427add8a036c69f1660fdf5954`.

## Three-client integration

[Run 50459039057](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50459039057), `three-client.json`: passed. 11 search cases, 6 list exchange directions with two entries, 3 tamper rejections, hierarchy reference 2 ancestors / 13 children / 1 METS association, database unchanged. Python 3.12.16/SQLite 3.45.1, PowerShell 7.6.10/SQLite 3.54.0, Chromium/SQLite WASM 3.54.1. Scope is the defined cases, not exhaustive equivalence of all queries.

## Production and offline verification

[Run 50459818596](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50459818596) overall failed; the `deploy` job completed and `public-build.txt` records the expected published commit. The final `live-cors` job failed. A successful deployment is not rolled back by a later test failure.

| Artifact evidence | Observation |
|---|---|
| `chromium-False.json`, `firefox-False.json` | Passed small synthetic databases including offline restart; local selection restored; 0 new catalogue download requests. |
| `chromium-True.json` | Passed complete catalogue; integrity ok, native read-only 1, foreign keys ok, FTS5 true; initial import/validation 17,736 ms, reopen 4,577 ms. Offline restart, reference result ID 47733 and saved list restoration passed; 25 cached shell assets; 0 catalogue download requests. |
| Site archive | Matching commit and pinned catalogue; 9 SQLite and 71 hash-wasm file hashes checked successfully. Build artifact predates mirror preparation (`catalogue-mirror.json` null); not proof of public mirror failure. |
| `pages-cors.json` | `status: failed`, empty `browserDiagnostics`, no probe results or exception. No claim about new CORS/HTTP behavior possible. |

All four supplied run ZIPs passed archive CRC checks. The archived site places `#cors` and `#corsResult` inside a closed `details#diagnostics`; the old live script clicks `#cors` without opening it. This reproduces the test/UX mismatch, but the original exception is missing. The proposed correction reveals the summary before clicking, retains mirror validation, and records the failing stage and sanitized error. A new live probe is required to establish actual public availability.

Previously, public full installation passed in run [50380209085](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50380209085) for an earlier application commit. The maintainer reported desktop PWA installation/offline use and mobile usability; mobile offline, controlled two-version PWA updates, actual second catalogue release and native Safari remain unverified. Do not generalize fixture tests to the full database in other browsers.

## Follow-up public compatibility probe

[Run 50463200220](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50463200220), `pages-cors.json`, tested 2026-12-19T08:05:42.290Z: `status: completed`, `stage: complete`. ZIP CRC passed. REST release metadata HTTP 200, immutable true, reported asset digest `sha256:1a129f7a0dcb130221cfb16ce6eed19d1faf67e35ea22e7fafed015d452b13e9`. Direct manifest, ZIP and REST asset browser requests remain blocked by CORS (console evidence). Same-origin Pages range GET HTTP 206, `bytes 0-63/212410397`, 64 bytes read, ZIP signature valid, 4,162 ms; no full download. Signed redirect query parameters redacted. This is a successful live rerun, not a new full public installation or two-version update test.


## Monitor visual edition v4

Implementation `e182083ec6d40580acbe5738e62f416e40e95980`, publication `a91aaa62d1e5fa66b6647c85b16002502aa5d0af`, workflow summary links `2e4a1ea5da61c248353d1a81567fbf075f0c6a3b`. The supplied local project context was exported from that last commit on 2026-12-19; no uncommitted changes were reported at export time.

[Run 50491922651](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50491922651), attempt 1, supplied artifact `rac-visual-reporting-50491922651-1.zip`: ZIP CRC passed; 117 files, 12 manifests, 91/91 SVG hashes and 11/11 relative SVG navigation targets verified. Historical v1–v3 graphics retained. This is artifact evidence, not an independent retrieval of the complete Actions run status.

Maintainer practical acceptance on 2026-12-19 (browser/platform not specified):

| Check | Result |
|---|---|
| Standalone SVG rendering | Passed |
| Native hover tooltips | Passed |
| Explore RF opens detail | Passed |
| Back to overview | Passed |
| Switch chart (treemap/sunburst) | Passed |
| Return from RF total treemap | Passed |
| DIMES links open archive descriptions | Passed |
| Workflow summary report links | Passed |

All eight reported checks passed. This does not establish universal browser, touch or assistive-technology compatibility or present-day digitization/access status. The next development milestone is v0.3.1a.

### Historical byte integrity on Windows

The supplied local context had CRLF drift in `data/snapshots/2026-12-18_065628000_UTC/summary.json` and `data/snapshots/2026-12-18_073458030_UTC/summary.json`. The exact published hashes are `5b17ab6b48aca9c2ca3c084859f443cd3d2eac538b7da3fda9d7825ba2b02485` and `4debaaf94030961aa0acdbcb6854ae392e26e037a38c991b2dc4fdb5d54c7067`, respectively. In a separate Linux test copy, replacing CRLF with LF restored both hashes, all four historical inputs passed verification, all 16 renderer tests and six new verifier tests passed, and the complete offline render succeeded. Historical SVG and manifest bytes were unchanged. The new verifier is read-only unless explicitly invoked with `--repair-line-endings`; the renderer's strict integrity rules are unchanged. Existing Windows checkout repair and the updated preview workflow remain to be verified by the maintainer.

Follow-up on 2026-12-19: the maintainer confirmed that `8347d0a` was committed and pushed successfully with a clean working tree. The attempted local Python commands did not execute because Python is not installed on the Windows development machine; this is not a regression-test result. Local repository updates use Windows PowerShell 5.1 and Git only. The checkout-only byte repair and the preview workflow still require confirmation. The existing Python verifier, its tests, the SVG renderer and the PowerShell 7.4+ product-module requirement remain unchanged.


### Monitor v4 closure and visual explorer v0.3.1a CI

The maintainer subsequently confirmed the PowerShell-only local repair output: four historical inputs verified, two restored. Reporting run 50506427716 reproduced all 117 files of 50491922651 byte for byte. Monitor v4 is closed.

The visual explorer integration run [50512331862](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50512331862) and full catalogue run [50513792816](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50513792816) tested toolkit commit `3c218c93c7fbbb54fab20afae8c29c9d24d5eb42`. Chromium and Firefox fixture tests passed, including offline visual explorer, selection restoration and synthetic version switching. macOS WebKit fixture passed in the integration run; Linux WebKit had the known OPFS limitation. In the full run, both supplied archives passed ZIP CRC; `chromium-True.json`, `chromium-False.json` and `firefox-False.json` report `passed`. Full Chromium opened 683,644 rows (1,219,403,776 bytes), passed SQLite integrity/foreign-key/FTS5/read-only checks, verified the reference parent and 13 children, and confirmed chart selection synchronization and hover detail with one visible row. All three full-run reports confirmed offline visual explorer, saved selection restoration, 27 shell assets and zero catalogue download requests during offline checks. Full import/validation 22,409 ms, reopen 7,147 ms (runner measurements; no internet download included).

See [visual explorer evidence](visual-archive-explorer.md) for scope. The tested build diagnostic label was still `0.3.0f`; the follow-up updates it to `0.3.1a`. Production deployment, practical acceptance with larger visible row populations, controlled PWA update, full Firefox/macOS and native Safari remain separate checks. No change to historical data, catalogue schema or application behavior is proposed by this documentation/version follow-up.

### Production deployment and practical UX feedback

Deployment run `50516760260` tested and published commit `8e7889c12890965f550107ba2cdc0bedeb2eeecc` with diagnostic version `0.3.1a`. Supplied Chromium (full and fixture), Firefox (fixture) and Pages/CORS reports passed; the build identity matched and the Pages mirror returned HTTP 206. The maintainer reported that the visual explorer could not be located and the running PWA version was not apparent; practical acceptance was not possible. The follow-up `0.3.1a.1` adds visible build and update state, catalogue readiness, direct visual navigation and copy controls for diagnostic/technical text. No acceptance or CI success is claimed for the follow-up until verified.

Local follow-up verification: 29 Node tests passed (including two build-probe tests covering equal, different, offline, unavailable and waiting states). Chromium DOM smoke with simulated catalogue rows passed direct visual navigation, selection, filtering, clipboard payload (permission boundary stubbed), and emulated touch. Local full browser fixture navigation was blocked by the execution environment (`ERR_BLOCKED_BY_ADMINISTRATOR`), so real SQLite/WASM/OPFS, native clipboard permissions and controlled old-to-new PWA update remain CI/manual checks.

### UX correction CI failure and service-worker lifecycle follow-up

Browser run [50519421221](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50519421221): both supplied fixture archives passed ZIP CRC but Chromium and Firefox reported `failed`. Both initialized SQLite/OPFS, rejected the intentionally damaged ZIP and opened the verified four-row fixture read-only. Screenshots show version `0.3.1a.1`, build `a5e882d`, green catalogue readiness, visible visual navigation and an open visual panel. Both timed out waiting for the published-build match message: the header incorrectly retained the waiting-update message while the offline shell already reported ready. The later copy, visual interaction and offline-restart checks were not reached. No successful deployment is inferred from this run.

The follow-up separates the network build comparison from service-worker lifecycle rendering, treats initial worker installation as distinct from an update, and restores the comparison status when a waiting worker is no longer waiting. The strict browser assertion is retained, with a specific diagnostic stage and additional status fields. Two Node regressions simulate first install and waiting-to-active/cleared transitions, including offline precedence. Real browser CI and practical acceptance remain pending; catalogue storage and worker activation policy are unchanged.

### UX acceptance and standalone archive preview

Deployment run 50520583443 (commit `de54e464971aa9d044112643d8349bd579a9dee2`) supplied passing Chromium full/fixture, Firefox fixture and public Pages/CORS evidence for v0.3.1a.1. The maintainer subsequently accepted the four UX checks (version/build, catalogue readiness, visual explorer discoverability and copy controls) in chat. This closes the UX feedback cycle, not the separate controlled two-version update or native mobile/Safari checks.

The v0.3.1b preview introduces the independent root entry and subtree-count drill-down described in [Visual Archive Explorer](visual-archive-explorer.md). 44 Node tests and simulated Chromium DOM navigation passed locally. A real Chromium fixture run could not reach localhost due to the execution environment restriction. Required CI, full-catalogue performance and production deployment are pending. Historical monitor inputs and outputs, catalogue schema and data repository are unchanged.

### Standalone archive preview: initial browser assertion

Run [50522747555](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50522747555), build `75c66f0`, failed in all three supplied fixture reports (Chromium, Firefox and macOS WebKit) at `navigate-first`, before catalogue import or hierarchy queries. All three ZIP CRC checks passed. The assertion used Playwright `is_disabled()` on the HTML fieldset `archiveControls`. A local Chromium reproduction confirmed that the fieldset reports `is_disabled() == False` even while its native `disabled` property is true and its descendant controls are effectively disabled. The follow-up checks both the native fieldset property and the effective disabled state of its controls; the application and readiness requirements are unchanged. The later hierarchy, offline and full-catalogue checks remain pending.


### v0.3.1b CI, deployment and practical feedback

All supplied ZIP CRC checks passed for runs 50524013885 (three fixture browsers), 50525431872 (full Chromium plus Chromium/Firefox fixtures) and 50526120833 (same three required tests plus public Pages/CORS). All browser result JSON reports `passed`; the public probe reports `completed`. Deployment build `5fc0dd2`. The maintainer confirmed the core functionality is usable and supplied screenshots of a 55-child Treemap and a nearly white Sunburst with 2,937 equally weighted direct children. Dense-chart appearance remains open. The separate single-report monitor change still requires its own live-run validation.

Local v0.3.1b.1 refinement: 46 Node tests passed (33 core/layout tests and 13 WASM/hash/explorer tests, including two new dense-sector and label regressions) using the existing vendor package from the supplied site build. All browser module syntax checks and the Python browser-test syntax check passed. A Chromium DOM smoke with 2,937 synthetic equal-weight RPC rows retained every node, synchronized selection across charts, showed the selected outline, opened a leaf and returned via the root; no page errors. In that smoke, 3,600 sampled points along radius 120 in a screenshot were tested for color (RGB channel spread >25 and minimum channel <220): the original one-unit white outline with antialiasing produced 0% colored samples, adaptive zero-width separators with crisp rasterization produced 100%. This is a local synthetic render comparison, not a real-catalogue benchmark or proof of cross-browser subpixel rendering. Actual browser/OPFS CI and practical acceptance of this refinement remain pending. No historical data or released catalogue bytes changed.

Historical Date Explorer v0.3.2 requirements accepted in principle: event-day/date-range queries, PowerShell datetime parameters alongside legacy years, precise/uncertain archival dates, common semantics across clients, and an interactive offline timeline. Full catalogue date inventory and schema decisions remain open.


### Dense chart acceptance and start of Historical Date Explorer

The maintainer reports that v0.3.1b.1 appears to work and Sunburst reacts better at high node counts. The exact IBEC Microforms path (2,937 direct children) was not retraced after exploratory clicks, so that specific real-catalogue visual check is not claimed. Record path rediscovery as a UX backlog item. The maintainer explicitly requested proceeding with date research.

The read-only v0.3.2a inventory uses the pinned schema-1 catalogue ZIP and database hashes, checks source metadata and row counts, and classifies own unitdate fields and node-level precision separately. Seven local tests cover partial and leap-month bounds, invalid and unsupported dates, the existing EAD-builder fixture, multiple and uncertain dates, malformed raw fields, verified local ZIP/database CLI, and rejection of unexpected ZIP members. The full public catalogue has not been downloaded or scanned locally for this increment. Full inventory evidence via the new manual workflow is required before schema or client search changes.

### Date inventory and experimental model benchmark

The full inventory artifact for run 50532063762 passed ZIP CRC; the report records 683,644 nodes, 557,664 unitdates and 546,552 nodes with valid normal values. See Historical Date Explorer for the observed precision distribution and limitations. The maintainer accepted event-centred date research and requested global metadata discovery, later resumable OCR research and auditable negative results.

The experimental v0.3.2b benchmark runs on a disposable verified copy of the pinned schema-1 catalogue. Five local benchmark regression tests passed on the EAD builder fixture: multiple/equal endpoints, partial and invalid dates, distinct node counts, exact METS association, old/new field coverage and full benchmark with source hash preservation and rejection of a bad hash, no artificial gaps filled, and verified ZIP CLI output and rejection of a bad ZIP hash. Full-catalogue measurements and any release/schema/client changes remain pending. No RAC API calls, document downloads or publication.


### Full model benchmark and schema-2 candidate

Run 50535218655: ZIP CRC passed, Markdown and JSON evidence. Baseline/dates/expanded compacted database sizes 1,203,388,416 / 1,274,425,344 / 1,289,306,112 bytes; ZIP sizes 191,962,706 / 201,074,959 / 201,956,325 bytes. 24,770 distinct nodes with a single-day field; 137,092 without valid own date. Expanded FTS full count for Kennedy 831 (0.062 ms median); Rockefeller 330,956 (10.989 ms median). These are native replacement-index benchmark measurements, not the final additive candidate or WASM/OPFS times.

Schema-2 candidate implemented with shared indexed date model, unchanged legacy index, additional-only external-content FTS and stable per-METS-title index. New regression tests cover phrase boundaries, cross-index AND, unlinked METS, VACUUM, source hash rejection, exact selection identity, missing schema structures and opt-in builder. Locally passed 20 catalogue/model tests, 7 inventory tests, 5 research-selection tests, 47 JavaScript/WASM tests (including 5 registry tests) and Python/WASM fixture parity on both schemas (11 existing query contracts per schema plus two new schema-2 SQL probes). Local WASM uses the existing exact-version vendor assets. Workflow YAML parsed; reviewed runtime checks passed. Native PowerShell and full-catalogue Chromium/OPFS require CI; candidate has not been built from the full catalogue locally. No public release, default manifest change, new public search API or deployment.


## Schema 2 candidate and precise-date search

Run [50537130071](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50537130071), supplied `rac-schema2-evidence-50537130071-1.zip`: candidate and legacy three-client integration passed. SHA-256 `05ecfb85c4c5bb33bd8a2022c4b1943851ec07c094b36b8898b7066c177db030`, 1,308,585,984 database bytes, 207,079,640 ZIP bytes. Four core-table digests unchanged. No publication. v0.3.2c introduces precise date filters, native PowerShell date objects, count-only queries and PWA controls. Local Python/WASM fixture parity: 11 legacy contracts on schema 1; 19 contracts on schema 2 (eight new date contracts and count comparisons). Five new Python tests passed. Actual local browser HTTP navigation was blocked by the execution environment (`ERR_BLOCKED_BY_ADMINISTRATOR`), so the new DOM/OPFS test and native PowerShell tests are pending in the candidate workflow. These are not yet production acceptance or full-catalogue date-interface results.

Run 50538974190: all 19 full-catalogue three-client query contracts passed; synthetic PWA date search and offline reopening passed. Reviewed candidate database SHA-256 `43885d2ef3f9711bf3b53a7835aa4b67ea4d8cfb043554e35e3dc102b21b21d7`, ZIP SHA-256 `e7a579f4c9e753864f37c06085759fb88414f516e1c97b288ddc10164841a111`. Release activation adds public-manifest verification, full date-count tests and synthetic schema-switch/old-list checks; these require CI and practical acceptance.


## Production date search and timeline preview

Supplied run 50541797370: ZIP CRC checks passed for Chromium, Firefox and Pages-CORS artifacts. Full Chromium and both fixture browser reports report `passed`; public build `c57903a83c7e6c9914a6ae256c05bcc00f6e54fa`. Maintainer confirmed the app update, existing V1 query, manual selection/download/opening of V2 and successful query. This confirms the version switch, not a separate manual test of every date match mode.

v0.3.2d adds an independent historical timeline on the already published schema-2 catalogue, no database changes. Local 54 Node/SQLite-WASM tests passed, including six new timeline tests; Python/WASM parity passed (11 schema-1 and 19 schema-2 query contracts, two schema-2 model probes, list exchange). Four shell-generator tests passed; the local built shell includes 31 assets. Chromium DOM smoke with mocked RPC responses passed initial bins, zoom, selected event, event window, transfer, negative control, pan and reset; not a full browser-worker/OPFS test. Browser integration extended to actual timeline operations on fixture and full catalogue, including offline and schema switching; CI and practical acceptance pending. See Historical Date Explorer for precise bin/count semantics and limitations.

## 2026-12-20 — Timeline deployment and global search preview

Supplied artifacts from 50595508544: all three ZIP CRC checks passed. Chromium full and fixture, Firefox fixture diagnostic entries record historical timeline checks online and offline, with 3 exact dates in the full catalogue, zero bins and transfer. Maintainer reports the basic timeline looks good but has minor UX points to consider; not a full manual acceptance.

v0.3.3a: expanded Global and Direct text scopes, exact totals and timeline scope transfer implemented on the existing V2. Local 38 Python tests and 56 JavaScript/WASM tests passed, including model tests 6/6 and historical date tests 5/5. Python/WASM parity 11 schema-1 and 26 schema-2 contracts including seven new global/direct contracts and totals, two model probes and list exchange. Local Chromium HTTP navigation to loopback failed with ERR_BLOCKED_BY_ADMINISTRATOR; real DOM/OPFS/browser screenshots, full dataset global counts and native PowerShell remain CI checks. The browser test adds success PNGs for fixed public research scenarios at two viewport sizes. Existing browser automation uses Playwright, not Selenium. No new catalogue or publication.


### Global search deployment attempt and visual acceptance

Run 50601232785 (build bfdc352): supplied Chromium and Firefox ZIPs passed CRC. Both fixture browser reports passed, including global search online/offline and version switching. Full Chromium opened the verified V2 catalogue (683,644 nodes, integrity/foreign keys OK, native read-only and FTS5), then failed at archive-root because two children are titled IBEC Microforms (IDs 71133 and 71037). Four root screenshots were produced; no Pages-CORS artifact supplied. Deployment is not confirmed. Visual inspection: desktop Sunburst is colored, dense sectors remain noisy; desktop and simulated 390px mobile Treemap/Sunburst display, but mobile labels are tiny and dense targets difficult to distinguish. No real mobile or dense IBEC rendering acceptance. Fix the test by traversing all same-title candidates, recording counts and requiring exactly one with 2,937 direct children, then reopening it by ID. Explicitly include resource rows for the global count contract. No production application or database changes. Rerun deployment checks before acceptance.

### 2026-12-20 — Research Statistics preview

Run 50602679802: supplied Chromium, Firefox and Pages-CORS ZIPs passed CRC; twelve success screenshots in full Chromium. v0.3.3b adds optional full-result statistics, exact linked-description and linked METS object counts, field contribution counts and complete finding-aid distributions; no new DB or schema. Local 2 independent fixture regression tests and 56 existing Node/WASM tests passed. Python/WASM parity passed on both schema fixtures (11 and 26 existing query contracts and 1/9 new statistics comparisons respectively). PowerShell, full OPFS timings and actual browser interaction remain CI checks; new screenshot and statistics tests prepared for browser deployment. Deep-link requirements recorded; digital discovery, individual indicators, descendant counts and weighting remain separate planned features.


### Research Statistics deployment attempt

Run 50605430926 (build 786ca7a): both supplied browser ZIPs passed CRC. Chromium and Firefox fixture reports failed at `navigate-first` in `assert_research_first`: the test expected 0.3.3a while both DOM diagnostics reported 0.3.3b. No full-catalogue or Pages-CORS report was supplied. Statistics browser integration and deployment are not confirmed by this run. Both initial and offline-restart version assertions now use the expected APP_VERSION extracted from the checked-out application source (not from the served page); mismatch remains a hard failure with explicit expected/actual values. No production application or database changes. Local syntax and isolated version-check regression probes passed; actual browser/OPFS rerun pending.


### 2026-12-20 — Digital Discovery preview

Run 50606331221 (public build `ff124063b7455df74258a791f82fd65259ca204d`): rechecked the three supplied ZIPs, all CRCs passed; Chromium fixture/full and Firefox fixture JSON reports say passed including offline restart; Pages-CORS report completed; 14 full-catalogue visual PNGs present. This confirms v0.3.3b deployment, not new discovery features.

v0.3.3c adds optional known-link browsing, own/descendant indicators in the result table, safe explicit DIMES paths and endpoint detail navigation. It keeps existing weights and exact-METS statistics unchanged. The in-memory roll-up deduplicates descriptions and does not change either database schema, any release, or original metadata. Local Node/WASM suite 58/58 passed (two new discovery/link regressions); changed JavaScript and browser test Python syntax checked. Actual PWA integration with the full catalogue, timing, visual acceptance and publication remain pending. See [visual explorer documentation](visual-archive-explorer.md#v033c--digital-discovery-browser-validation-pending).


### 2026-12-20 — Digital Discovery deployment and Visual Research preview

Run 50609577963: verified CRCs of the supplied Chromium, Firefox and Pages-CORS ZIPs; Chromium full/fixture and Firefox fixture reports passed; discovery diagnostics confirm 88 full-catalogue filtered roots online and offline. This establishes v0.3.3c browser evidence. Maintainer requests Chromium and Firefox artifacts for routine UI updates; Pages-CORS artifact only for failures or download/release changes. Keep the CORS gate and confirm the overall deployment conclusion.

v0.3.3d introduces exact METS-count and linked-description ratio layout weights, exact calendar drill-down with breadcrumbs, and optional own-link filtering in the timeline and web research. Local 61/61 Node/WASM tests passed (including three new tests), changed JS and browser-test syntax checked; full catalogue and actual PWA interaction not run locally. Browser workflow extended to exercise both weight modes, zero-weight picker accessibility, calendar drill and back navigation, filtered transfer and online/offline parity. Eight new desktop/narrow visual screenshots are planned. No new catalogue, API requests or native client changes. Full deployment and visual review pending.

## v0.3.3e – shareable research and media links (20 December 2026)

- Run 50611565784: v0.3.3d Chromium full/fixture and Firefox fixture browser evidence passed, 28 screenshots; public publication completion not independently checked (Pages-CORS upload optional).
- Local 68 JavaScript/WASM tests passed. Chromium DOMParser smoke with three original METS fixture files: two explicit PDF links, legacy insecure Fedora URL ignored. No live media retrieval.
- New browser tests: pending pinned archive link through first installation, explicit METS metadata interception, offline pinned search/visual/timeline restoration including IBEC, copy pinned/moving links; native PowerShell URL generation in browser build job. Pending CI; local HTTP navigation is blocked by the browser environment and pwsh is not installed. No catalogue or data repository changes.

## 2026-12-20 — METS media inventory preview

Maintainer reports multi-tab and PWA-to-browser deep links working in v0.3.3e.2, with some links under one second and a remaining 5–7 second transition delay. This is practical feedback, not verified CI or an identified cause of the delay. The last supplied fast-start browser run 50626567227 is separate.

The media inventory reuses the established pinned Git acquisition, verifies every METS blob and total XML byte count, and classifies explicit FLocat addresses without dereferencing them. Local tests: 8/8 new tests (including three original METS fixtures, URI safety, scope, deduplication, malformed XML and tampered Git blob); 15/15 existing bulk tests; 14/14 existing METS tests; 26 Action files, no reviewed-runtime violations. Full pinned-tree acquisition and resulting counts not yet measured. No live media or RAC API requests, no app deployment or catalogue change. Direct asset probes remain paused after earlier 403.
