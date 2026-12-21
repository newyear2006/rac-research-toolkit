# RAC Research Toolkit — roadmap

**Status: 2026-12-21.** [Start researching](https://newyear2006.github.io/rac-research-toolkit/) · [README](README.md) · [Current checkpoint](docs/development-handoff-2026-12-20.md) · [Earlier evidence](docs/validation-2026-12-19.md) · [Workflows](WORKFLOWS.md)

✅ Validated in stated scope · 🟢 Published / operational · 🟡 Implemented, verification open · 🔴 Blocked · 🎯 Next · ⬜ Planned · ⏸ Paused

## At a glance

| Phase | Status | Outcome |
|---|---|---|
| v0.1–0.2 | ✅ Foundation validated | Monitor, metadata, reproducible catalogue and distribution |
| v0.3.0a–e | ✅ Research clients validated | Native PowerShell, browser explorer, local catalogue and offline PWA |
| v0.3.0f | 🟢 Published; live probe passed | Three-client parity, research-first interface, full Chromium offline; corrected public probe completed |
| Monitor visual edition v4 | ✅ Published and practically validated | Native SVG drill-down, paired views and live DIMES links; 8/8 maintainer acceptance checks passed |
| v0.3.1a–c | 🟡 a accepted; b deployed and usable, display refinement pending | Visual Archive Explorer: browse instead of requiring a search term |
| v0.3.2 | 🟡 Schema 2 published, date search deployed, V1→V2 switch accepted; timeline deployed; basic UX positive, minor issues open | Historical Date Explorer: precise date filters, event-centred research and interactive timeline |
| v0.3.3a–f | ✅ Latest browser gate passed (f.3c); practical multi-tab and selected media access confirmed | Global search, statistics, visual research, deep links, fast startup, shared catalogue service, online discovery and direct media access |
| v0.3.3g | 🟡 g.2 browser tests passed; g.2a local photo pilot implemented, CI open | Optional synthetic/local photo layer; g.1/g.1a complete; real IIIF address evidence and persistent cache later; external media pause remains |
| v0.4.0 | ⬜ Planned after historical image Treemap | Resolve historical archive citations |
| v0.4.1 | ⬜ Planned | Prepare digitization requests |
| v0.5.0 | ⬜ Planned | Historical source discovery |
| v0.5.1 | ⬜ Planned | Resumable document text/OCR research and negative-search evidence |
| v0.6.0 | ⬜ Long term | Research knowledge graph |

## Researcher's journey

| User goal | Status | Acceptance criteria / next action |
|---|---|---|
| 🔎 Discover | ✅ | Search and filter metadata consistently across three clients; add visual browsing as an equal entry point (v0.3.1). |
| 📚 Understand | ✅ | Browse hierarchy and readable source context; clarify evidence versus access status. |
| 🔖 Collect | ✅ | Save/export selections and exchange between clients; multiple named lists and notes remain planned. |
| 📴 Work offline | ✅ | Chromium full catalogue offline restart; Firefox fixtures; desktop practical installation. Mobile offline and two-version PWA updates still open. |
| 🧾 Cite | ⬜ | Resolve historical citations, show candidates and evidence, preserve uncertainty and provide copyable citations. |
| 📄 Request | ⬜ | Check access, prioritize sources, draft requests for human review and manual RACcess submission. |
| 🕸️ Connect | ⬜ | Find related evidence in local documents and represent sourced relationships. |

## Current release gate

- ✅ Full Chromium and synthetic Chromium/Firefox tests, including offline restart and selection restoration (50459818596).
- ✅ Three-client test: 11 search cases, six exchanges, three tamper rejections (50459039057).
- 🟢 Pages deployment job and published commit preflight completed for 1c2857883f4361edffa5694037284203e15243c8.
- ✅ Corrected public CORS probe completed ([50463200220](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50463200220)): metadata HTTP 200, Pages mirror HTTP 206, ZIP signature and 64-byte range correct. Direct release and REST asset paths remain CORS-blocked.
- ✅ v0.3.1a browser integration and full catalogue CI passed (50512331862, 50513792816); tested commit `3c218c93c7fbbb54fab20afae8c29c9d24d5eb42`.
- ✅ v0.3.1a.1 UX correction deployed (50520583443, `de54e46`); maintainer accepted version/status visibility, visual navigation and copy controls. Controlled two-version PWA update, native Safari, full Firefox/macOS and mobile offline remain separate checks.
- ✅ v0.3.1b standalone archive-root browsing and description-count drill-down: browser CI (50524013885), full catalogue (50525431872) and production (50526120833, `5fc0dd2`) passed in their documented scopes. Maintainer found it usable; dense Sunburst rendering needs refinement.
- 🟡 v0.3.1b.1 removes fill-erasing outlines and antialias gaps in dense rings; improves readable Treemap labels and current breadcrumbs. Deployment run 50530252198 passed; maintainer reports dense Sunburst responds better, exact IBEC path not retraced. Add path rediscovery/navigation UX to backlog. METS and search-match measures remain pending.

## Foundation and engineering milestones

| Version | Status | Validated scope / remaining limitation |
|---|---|---|
| v0.1.0–0.1.1 | ✅ | API diagnostics and monitor compatibility |
| v0.2.0 | ✅ | Extended statistics |
| v0.2.1 | 🟢 | Global monitor: manual productive run; 23,902 online descriptions reconciled (23,899 objects, 3 collections). First scheduled run and production comparison not confirmed here. |
| v0.2.2 | ✅ | Serial and two-worker small probe; actual concurrent HTTP overlap not demonstrated, no higher-rate permission inferred. |
| v0.2.2a | ✅ | Dated SVG reporting, 20 SVGs across three reports. |
| Monitor visual edition v2 | ✅ | Compact charts, latest-report page, online hierarchy treemap/sunburst and RF size treemap; superseded by v3. |
| Monitor visual edition v3 | ✅ | User confirmed native tooltips and live DIMES links in GitHub Raw SVGs. |
| Monitor visual edition v4 | ✅ | Published; artifact run 50491922651 validated, 8/8 maintainer browser and workflow-summary checks passed on 2026-12-19; 50506427716 reproduced all 117 artifact files byte-exactly; maintainer confirmed 4 historical inputs verified, 2 local CRLF repairs. |
| v0.2.2b | ✅ | Seven-request batch preview; child online filter not reliable in RG12. |
| v0.2.2c | ⏸ | Direct digital asset HEAD stopped after HTTP 403; no circumvention or untested manifest retrieval. |
| v0.2.2d | ✅ | 23,106 METS parsed; 2,837 with PREMIS size metadata. |
| v0.2.2e | ✅ | 23,083 exact METS/EAD associations to 22,809 distinct components; DIMES identity remains separate. |
| v0.2.2f | ✅ | 1,250 EAD finding aids (two documented repairs), 682,394 components, 654,702 file/item components; incremental transfer/cache reuse across runners open. |
| v0.2.3 | ✅ | Schema-1 catalogue, 683,644 searchable rows; automated incremental indexing open. |
| v0.2.3a–c | ✅ | Immutable data release, independent Windows/Linux and native PowerShell checks; 34 cross-language/Pester tests across both OSes. |
| v0.2.3d | ✅ | Automatic verified cache/provider installation on Windows and Ubuntu; two actual historical releases not yet available for switching. |
| v0.3.0a | ✅ | Native explorer, 18 cmdlets, 42 Pester cases on Windows/Ubuntu; interactive Out-GridView use confirmed. |
| v0.3.0b | ✅ | SQLite WASM + OPFS: full Chromium, Firefox/macOS WebKit fixtures; Linux WebKit lacks required OPFS API. |
| v0.3.0c | 🟢 | Catalogue manager: SHA-256 recheck, synthetic version switching, automatic Pages fallback and existing OPFS migration; real second release pending. |
| v0.3.0d | 🟢 | Browser hierarchy, table, details, JSON/CSV; full public installation validated for earlier build (50380209085). |
| CI/CD | ✅ | Parameter-free browser entry points, separated deployment and tests; runtime baseline validated. Live verification regression resolved in the separate compatibility run above. |
| v0.3.0e | ✅ | PWA shell, OPFS reuse, local selection, desktop install; full offline Chromium and fixture Firefox validated. |
| v0.3.0f | ✅ | Three-client compatibility (50459039057); research-first UI tests pass. Public live verification tracked separately. |

Historical experiments, failures, methodology and evidence are retained in [documentation](docs/README.md), [dated reports](reports/) and the [previous roadmap](https://github.com/newyear2006/rac-research-toolkit/blob/1c2857883f4361edffa5694037284203e15243c8/ROADMAP.md). Status refers to the tested scope, not universal compatibility.

## Visual Archive Explorer — v0.3.1

**Discover without having to know a search term.** Visual browsing is an equal entry point alongside full-text search, not a replacement for it.

| Milestone | Status | Acceptance criteria |
|---|---|---|
| Reporting v4 | ✅ | Native linked RF views, chart switching, visible return, live DIMES actions and workflow summary accepted in practice. |
| v0.3.1a | ✅ deployed; UX correction accepted | Inline SVG treemap/sunburst of visible loaded rows, grouped by finding aid; synchronized selection, full names and counts, native selector and titles retained. 27 Node tests and local simulated Chromium desktop/touch smoke passed; WASM/OPFS and offline CI passed in Chromium and Firefox fixtures, plus full Chromium (50513792816); full-catalogue chart check used one visible row. [Preview guide](docs/visual-archive-explorer.md). |
| v0.3.1b | ✅ deployed; core function accepted | Independent archive-root entry on a ready catalogue, without prior search, table loading or extra load button; query the local read-only SQLite hierarchy on demand; stable node identities, breadcrumbs, root return and chart switching at the same hierarchy position, no network requirement. Explicit measures for all descriptions, linked METS and search matches; never equate missing METS with offline. |
| v0.3.1b.1 | ✅ deployed; maintainer reports improved dense Sunburst | Preserve all direct nodes even at 2,937 equal weights; adaptive SVG separators, pixel-aligned dense fills, visible selection, sparse labels and current breadcrumb. |
| v0.3.1c | ⬜ | Keyboard and touch navigation, visible actions plus optional context menu, open records, add to research list, copy archival paths and verified links. |

Keep the dated monitor SVGs script-free and immutable. Live monitor scopes and EAD/SQLite catalogue identities and denominators must remain distinct until an explicit, verified crosswalk is available. No unsupported subdivisions or inferred digitization rates. Historical Date Explorer v0.3.2 is now the active development track, before Citation Resolver v0.4.0; remaining visual explorer actions stay on the roadmap.

## Historical Date Explorer — v0.3.2

**Research from an event date, without needing a search term.** The maintainer confirmed the goal and proposed PowerShell parameters on 2026-12-19.

| Increment | Acceptance criteria |
|---|---|
| v0.3.2a – Date inventory (full scan validated) | Read-only full catalogue analysis of original EAD date text and normalized attributes, precision, ranges, multiple dates, invalid/unknown and uncertain values. Report counts and representative examples before defining a migration. |
| v0.3.2b – Indexed date model | Preserve source text/attributes and multiple non-contiguous dates; represent precision and uncertainty independently of interval bounds. Evaluate a separate indexed `archival_date_fields` table (schema 1 already uses `node_dates` as an index name); release a new immutable catalogue if needed, retaining the current release and backward compatibility. |
| v0.3.2c – Three-client date filtering | Retain `-YearFrom` and `-YearTo`; add PowerShell `[datetime]` `-Date`, `-DateFrom`, `-DateTo`, and typed output when precision permits. Provide equivalent Python CLI and browser filters, including date-only research, overlap/containment, precision and unknown-date handling. Distinguish day-level evidence from broad possible matches; do not fabricate exact dates from year/month bounds. Verify parity across clients. |
| v0.3.2d – Interactive historical timeline | Start at a user-selected event date or interval, zoom/pan between years, months and days, and transfer a selected bin or event window into ordinary research and its loaded-result charts, with visible precision and provenance. Direct full-catalogue match weighting of the independent archive tree is deferred. Local read-only indexed queries; support offline use and optional text filters. Distinguish archival description dates from dates of events mentioned in documents. |

Date inventory run 50532063762 and full model benchmark run 50535218655 completed. The schema-2 candidate preserves core records and the legacy FTS index, adds indexed dates, three additional metadata fields and separately indexed METS titles. Full candidate verification run 50537130071 passed (1,308,585,984 database bytes, 207,079,640 ZIP bytes; four core-table digests unchanged; legacy search and three-client selection exchange passed). v0.3.2c implements precise date filters, counts and original date details; full three-client date validation passed in run 50538974190 (19 contracts, synthetic actual PWA online/offline). The public global-search interface remains planned. See [Historical Date Explorer](docs/historical-date-explorer.md). Schema 2 was published using that candidate; full Chromium date search, synthetic Firefox/Chromium schema switching and public deployment passed in run 50541797370. Maintainer confirmed the old V1 catalogue remained usable after updating the app and that V2 downloaded, opened and supported a query. v0.3.2d full Chromium and fixture Chromium/Firefox online/offline timeline passed in deployment run 50595508544; maintainer reports good basic appearance with minor UX points pending. v0.3.3a implements global/direct scopes and exact totals across clients, including the timeline. Three-client run 50599337559 passed; deployment run 50601232785 stopped at a non-unique IBEC title in the new visual test. Run 50602679802 deployed v0.3.3a and supplied 12 visual screenshots. v0.3.3b full-result field/finding-aid/METS statistics passed three-client run 50604644673 and deployed in run 50606331221 after the dynamic version-test correction; all three browser runs passed, with 14 visual screenshots. v0.3.3c implements read-only cached own/descendant digital-link evidence, result indicators, explicit DIMES links and optional filtered archive navigation; deployed in run 50609577963 (all three browser runs passed; 88 filtered roots; 20 visual PNGs). v0.3.3d implements alternative archive weights, exact calendar drill-down and a browser-only own-link timeline/research filter; browser CI passed in run 50611565784 (publication completion not independently checked). v0.3.3e URL contract, copy actions, identity resolution and opt-in pinned METS media-link retrieval passed the browser tests in run 50615687597 (publication completion not independently checked). Maintainer confirmed links work but reported repeated slow database checks, a second-tab lock and unreachable storage.rockarch.org media URLs. v0.3.1c research actions and path rediscovery remain open; date research is the next active development track.

## Ongoing work across every phase

| Area | Next steps |
|---|---|
| Research UX | Responsive layouts, readable result/detail views, empty/error states, keyboard and screen-reader testing, German/English localization; rediscover a visited archive path by title/path search, and evaluate local recent paths without exporting private research history. |
| Evidence | Immutable catalogue releases, exact source identities, provenance and uncertainty; retain scientific detail behind disclosure controls. |
| Reliability | Validate controlled PWA update, real historical switching when second catalogue exists, local backups/export, incremental processing. |
| Privacy | Keep personal research local; no automatic RACcess submission; no public/private data mixing. |
| Monitoring | Continue bounded, sequential live RAC measurements; maintain compatibility probes without repeated full downloads. |

## Engineering conventions

PowerShell 7.4+ (native objects/pipelines, no Windows PowerShell 5.1 target), Python and browser share SQLite/FTS5 and the selection format. Code and immutable public catalogue assets live in separate repositories. Never overwrite historical releases or dated reports. Use reviewed Action runtimes, parameterized read-only SQL, explicit public source references and local private files. After module updates disconnect/remove/reimport with `-Force` or start a fresh PowerShell session. Preserve OPFS names and app scope across updates. See [research UX](docs/research-ux.md), [documentation maintenance](docs/README.md) and [development handoff](AGENTS.md).

## Global metadata search and negative-search evidence

- v0.3.3: field-independent query across retained descriptive metadata, including resource nodes, exact total counts, field and finding-aid distributions, and optional date/hierarchy filters. The replacement-index benchmark validated the size envelope. The schema-2 candidate instead keeps the six-field index unchanged, with a nonduplicating additional three-field index and separate METS-title index; measure the actual footprint and deduplicated node search. Preserve title boundaries and separate unlinked METS evidence. Measure database/download growth and native/browser query latency before release; exclude raw JSON keys and unsupported claims of full document coverage. Trigram substring indexing is a separate size/performance decision.
- v0.3.3c (deployed) / v0.3.3d (browser CI passed): optional discovery mode for learners and casual visitors: keep all paths to known digital-object links, distinguish own links from descendant links and absence of known links (not proof of non-digitization), show indicators in search and details, add count/ratio weighting and a timeline filter. Timeline drill-down: click selects, double-click or explicit button opens exact calendar children (decade/year/month/day), with breadcrumbs and time root. Retain free resolution/event navigation and transfer digital filter to research. Preserve unrestricted navigation by default; do not infer availability or accessibility from the catalogue. Record performance and visual evidence on real catalogue, including zero-result paths and mobile layouts. Link to later digitization-request assistance.
- v0.5.1: optional local document research store, separate from the immutable catalogue. Prefer permitted existing OCR/text layers; evaluate extraction and OCR feasibility, permissions and responsible request limits before bulk retrieval. No automated document download is authorized by this roadmap. Pin the corpus identity and query semantics at job creation; retain durable per-document/page checkpoints, retryable failures, content hashes, extraction versions and coverage. Pause/resume after restart; newly added or changed documents require an explicit delta job or update. Distinguish no match in available text, partial/unreadable text, inaccessible, failed and pending. Report denominator, exclusions and uncertainties, with reproducible search configuration and page/source references. Zero matches never proves absence in unreadable, unindexed or non-digitized originals; OCR and name variants limit conclusions. Keep private research local.

### Visual acceptance evidence

Retain Playwright as the browser automation framework. Add success screenshots at desktop (1440×1000) and narrow/mobile viewport (390×844) for public, reproducible scenarios on the full Chromium catalogue, including archive root and the reported 2,937-entry IBEC Microforms Sunburst, historical daily timeline, and global search/results. Screenshots are diagnostic evidence, not automated proof of visual quality or real mobile device testing. Future work: all four timeline scales, tablet viewport, stable screenshot baselines with explicit review, keyboard/accessibility checks and measured responsiveness. Human acceptance of research UX remains distinct.

- v0.3.3e (implemented, CI pending): shareable HTTPS deep links for search, visual explorer and timeline; preserve pending parameters through explicit first catalogue installation, distinguish pinned catalogue/algorithm from moving default, prefer unique source identities, qualify numeric IDs with catalogue version, validate ambiguous/missing identities without silent substitution. Copy research links without personal lists. Include the archive weighting and exact timeline drill path/range in shareable links. PowerShell URL generation/opening and installed-PWA launch/link capture are capability-dependent; retain normal browser fallback. Test online/offline, duplicate IBEC titles, history navigation and initial install.

- Digital source access: promote stored DIMES links and explicitly advertised supported HTTPS media addresses from checksum-verified METS on request; never invent URLs or infer reachability from a metadata link. Future optional media-link inventory could make direct links immediately available offline as addresses, without fetching media. See [research links](docs/research-links.md).

### Catalogue startup, multiple windows and media availability

- v0.3.3e.1: retain complete import SHA-256, SQLite integrity and foreign-key validation. Fast reopen only with matching immutable identity and recorded successful full validation; check current logical size, metadata, read-only state and schema/FTS probes. Never report skipped scans as fresh results. Incomplete historical evidence requires fresh hash and full checks. Explicit full verification remains available. Deep links defer unrelated views; normal startup retains its automatic overview. Record cold/warm timings and deferred-view evidence in browser CI. Fast reopen does not detect every possible storage corruption; it relies on the previously verified read-only bytes.
- v0.3.3e.2: prototype a shared local query owner using a dedicated OPFS worker and inter-window coordination. Retain exclusive lock until safe delegation is proven. Verify concurrent independent queries, owner close/crash recovery, offline, version isolation and PWA/browser profile boundaries; no duplicated catalogue files. Consider single-window link routing as a fallback.
- v0.3.3f: inventory already retained METS media URLs by type and host; separately measure current public accessibility (including reported stale storage.rockarch.org links) using permitted official interfaces, bounded request rates and no automatic media downloads. Store observed availability and date separately from immutable metadata; never infer public access from a METS link or invent replacement URLs. Provide optional last-confirmed online filter and prominent source actions. Keep full negative-search evidence semantics.

- Fast-start run 50623563348 (build 9c9996a): Chromium and Firefox fixtures passed warm/cold fast reopen and full revalidation of a legacy marker; the new recheck reset visible results before the offline-selection test, which timed out attempting to save an empty selection. Restore and verify the reference result before saving, and assert one visible/selected row. Full-catalogue timing and deployment remain pending.

- Fast-start run 50626567227 (build 4c282ed): full Chromium and both browser fixtures passed. Full-catalogue cold reopen 18 ms, warm reopen 3 ms, full install 25,884 ms.
- v0.3.3e.2 shared catalogue service candidate: Web Locks elect one page as owner; BroadcastChannel routes local requests to one dedicated OPFS worker. Original worker-side OPFS lock retained; no new DB files. Per-tab selected/active tags are explicit; cached read-only connections are per catalogue identity. Requests are serialized and results/progress addressed to the requesting tab only. Closing the owner elects a successor; reads can retry with the original context, interrupted import/download/verification are not automatically repeated. Full validation failure invalidates the affected catalogue in all tabs. Browser profile/storage partition boundaries remain; a suspended but still open owner can delay queries. Same-origin pages are the trust boundary. No cross-profile support or guarantee of immediate recovery from OS/browser suspension. Saved research lists remain shared by catalogue identity, not live-synchronized. Validate actual OPFS multi-tab handover and simultaneous V1/V2 in Chromium/Firefox before considering the candidate proven. Media availability remains separate.

### 20 December follow-up — media inventory

- Maintainer reports v0.3.3e.2 works across multiple browser tabs; copied deep links sometimes open in under one second; PWA-to-browser links work with a remaining 5–7 second delay described as verification. Actual cause of this delay and formal CI evidence remain open. No further change to worker/OPFS in this patch.
- v0.3.3f.1: offline analysis of all 23,106 pinned METS XML blobs, metadata classifications, per-file and distinct-address counts, source hashes and a separate reusable register. Implemented; full tree workflow pending. No new catalogue or media endpoint requests.
- v0.3.3f.2: review evidence and permitted official current metadata mechanisms before any live probes; previous direct-asset 403 pause remains in effect. Separate availability observations (timestamp, source, status, scope) from the immutable catalogue. Do not equate historical hosts with verified failures. Unknown/blocked/failed/not checked are distinct states.
- Later: optional last-confirmed online filter and prominent verified-source actions, with no silent URL substitution; retain known-link discovery and OCR/negative-search scope.

### 20 December follow-up — current media identity preview

- Media inventory run 50641078001: all 23,106 pinned METS XML files verified and parsed; 23,078 historical Fedora/Storage references, 14 explicit IIIF candidates, 23,098 recognized identities. Zero direct media/API calls; availability not checked. Compact report checksums verified; full register retained separately.
- v0.3.3f.2a: bounded [identity preview](docs/media-identity-preview.md) using 16 existing METS samples, pinned EAD and the saved 23,902-record online inventory. Explicit opt-in for at most eight public API detail GETs (10-second spacing, no retries, stop on failure). Match typed ArchivesSpace URI rather than titles; preserve ambiguity and advertised files as metadata only. Implemented; live evidence pending. Direct-media 403 pause remains.
- v0.3.3f.2b/f.3: separate register and discovery integration only after evidence review; no catalogue or PWA changes in this preview.

### 20 December follow-up — media availability register

- Identity run 50650012949: eight successful detail GETs; seven exact archival description matches, one incorrect same-title candidate rejected, fourteen explicit IIIF PDF/manifest addresses. Maintainer opened all three tested PDFs; selectable text and poor handwriting recognition observed. No automated media requests; no general OCR coverage claim.
- v0.3.3f.2b: [offline register preview](docs/media-availability-register.md) reuses the pinned raw identity artifact and exact V2 catalogue, measures explicit DIMES link coverage and preserves separate manual access evidence. No new RAC queries or deployment. Full catalogue join pending CI; seek supported bulk current metadata before scaling. v0.3.3f.3 discovery integration remains pending.

### 20 December follow-up — deterministic offline identity hypothesis

- Run 50657017109: seven exact V2 joins, fourteen current advertised links, three manual PDF observations; zero explicit DIMES links found by the existing extraction. Full archive coverage remains unresolved.
- v0.3.3f.2c: [offline identity crosswalk](docs/media-offline-crosswalk.md). Discovered UUIDv5 (DNS namespace, exact ArchivesSpace URI) + base57 encoding on seven reviewed object pairs; one wrong same-title pair rejected. Independent 27/27 saved collection response hashes and ID pairs reproduced locally. Full catalogue, saved online index and pinned original METS reconciliation pending CI. No generated media URLs, new RAC queries or deployment.
- Maintainer prefers offline analysis first, a separately persisted, bounded and policy-compliant metadata experiment only if needed, institutional contact last unless access clarification is necessary. Reusable archive-specific adapters, typed evidence and checkpointing for future archives; direct automated media access pause remains. v0.3.3f.3 integration after crosswalk evidence review.

### 20 December follow-up — online discovery register

- Run 50662087979: all 23,902 saved online identities matched unique V2 nodes; 22,531 also have exact historical METS, 1,371 do not, and 278 historical nodes lack a saved online observation. Union 24,180. Zero ambiguity or type conflicts, zero new RAC/media requests. All 23,106 pinned METS files verified in that run. 1,809 title differences illustrate why titles must not serve as identity keys. Eight additional rule-matched saved child rows contain 16 explicit media links; no automated access proof.
- v0.3.3f.3a: [unpublished online discovery sidecar](docs/online-discovery-register.md), exact V2 hash-bound, deterministic compact JSON and manifest; recompute crosswalk against pinned evidence, preserve 30 literal media addresses and three manual PDF observations with separate provenance. Implemented; candidate generation pending full catalogue workflow. No new RAC queries, media calls, catalogue changes or deployment.
- v0.3.3f.3b/c: review candidate, explicitly publish independent sidecar, integrate optional snapshot discovery and prominent current media/DIMES navigation with safe offline behavior. No general OCR claim. Archive-specific identity adapters and a separately checkpointed metadata lab remain future options; offline analysis first, no automated media-access resumption without access review.

- v0.3.3f.3a: candidate run `50666196896` reports exact 24,180 union / 23,902 snapshot-online / 1,371 snapshot-only / 278 METS-only nodes, 30 literal addresses for 15 nodes and 1,161,951 register bytes. Reviewed evidence; candidate files must be separately hash-verified before publication.
- v0.3.3f.3b: [tagged data sidecar publication and browser integration](docs/online-discovery-register.md), exact V2 binding, read-only ancestor and own-node filters across explorer/search/timeline, pinned deep links, cached offline assets, literal media links and explicit DIMES navigation. Old `digital=only` semantics preserved. Implemented; data tag, full browser CI and practical acceptance pending. v0.3.3f.3c: further direct media resolution and evidence-based availability remain separate, no automated media retrieval or bulk live queries.

- v0.3.3f.3b: browser run `50670155935` (build `037d8d2`) passed full Chromium and Chromium/Firefox fixtures; maintainer confirmed the online explorer and exact DIMES object navigation. On 2026-12-20 the maintainer directly opened both viewer pages and the PDF for object `PCPDtFVVkCFKq2zze7F6mr`; its existing OCR text contains recognition and column-order errors despite a legible scan. This is a separate manual observation, not a bulk availability or text-quality claim.
- v0.3.3f.3c: [direct media access](docs/online-discovery-register.md#direct-media-access), primary `/view` action for observed object paths, explicit/independently observed PDF vs optional unconfirmed pattern, no automatic requests, streamlined end points. Browser CI and practical acceptance pending. Pinned sidecar and filter counts remain unchanged. Preserve original title, consider optional orthographic variants in v0.5.0; page/canvas linking in v0.4.0, text-layer extraction, page-specific quality and targeted OCR/HTR in v0.5.1. No bulk media retrieval.

- v0.3.3f.3c browser evidence run 50674943552 (build 3ff1961): Chromium full and fixture, Firefox fixture passed; 30 screenshots, unchanged register counts, offline and multi-tab behavior. Public final deployment and external media access are separate. v0.3.3g.1: [offline IIIF thumbnail candidate inventory](docs/thumbnail-inventory.md), pinned EAD/METS and online register, structured photo evidence vs title/ancestor hints, distinct ancestor coverage and literal image references. Implemented; full CI inventory pending. v0.3.3g.2: asynchronous historical image Treemap with synthetic-image tests first; v0.3.3g.3: optional persistent quota-aware media cache. Live image/manifest retrieval stays paused until access conditions are resolved; no guessed service IDs, image mirroring or automatic requests. Citation Resolver, OCR/HTR and cross-archive adapters follow.

- v0.3.3g.1 full inventory run `50683010359`: 276 candidate nodes (1 saved genre observation, 42 own-title hints, 233 ancestor hints), 0 confirmed thumbnail URLs; 1,250 EAD and 23,106 METS files verified. v0.3.3g.1a standalone offline inspector applied by maintainer; optional manual diagnostic only, no deployment. Next v0.3.3g.2: local synthetic-image prototype; keep live media pause in force. See [current checkpoint](docs/development-handoff-2026-12-20.md).

- 2026-12-21: v0.3.3g.2 [synthetic image Treemap](docs/thumbnail-inventory.md#v033g2--synthetic-image-treemap) implemented, with 300 ms dwell, visible CSS-pixel size thresholds, bounded queue, cancellation and session reuse. 67 core Node tests (8 new) and 27 exact-version SQLite-WASM tests passed locally; 5 shell tests passed. Simulated Chromium hierarchy and local response boundary exercised desktop/mobile rendering, switching and drill-down. Actual PWA/OPFS browser CI, offline restart, multi-tab integration and deployment remain open. No new catalogue or media traffic; no real images.
- Licensing build `0b45f2f` passed Chromium full/fixture and Firefox fixture in run `50691445100`; public Pages check confirmed that commit. OpenTimestamps checkpoint run `50691290419` and upgrade run `50747309815` produced a preserved original and upgraded proof with three Bitcoin attestations; maintainer confirmed archival after hash-gated log LF repair. Independent blockchain verification remains open; it does not block development.

- 2026-12-21: g.2 run `50753953827` (build `ddc1782`) full/fixture Chromium and fixture Firefox passed. g.2a [local photo pilot](docs/thumbnail-inventory.md#v033g2a--local-photo-pilot-fa003-2026-12-21) implemented for five exact FA003 portrait candidates, no historical image bytes or external URLs obtained. 71 core tests, 5 shell tests and simulated Chromium DOM passed locally. Actual g.2a CI and deployment open; prior access pause unchanged.
