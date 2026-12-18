# v0.3.0b – Browser Technology Lab (preview)

> Historical technology-lab record. The four old workflow inputs described below have been retired. For current instructions use [WORKFLOWS.md](../WORKFLOWS.md); the production URL and catalogue storage layout are unchanged.

Independent RAC metadata research. This experiment reuses the full immutable schema-1 SQLite catalogue. It does not publish private queries, documents or research lists; no requests to RAC services are needed. It is not yet a PWA or a production browser catalogue manager.

## Fixed inputs and provenance

`browser-lab/catalogue-manifest.json` is byte-identical to the manifest in release preparation run 50313866840, `release-assets/catalogue-manifest.json` (SHA-256 `2e7dc56287457939dd8b02fea7ceece4998200635e480d2d3276f533523c3c1a`). The source release remains immutable; the browser doesn't trust a downloaded substitute manifest. Release URL:

https://github.com/newyear2006/rac-research-data/releases/tag/catalogue-2026-12-18-v1

ZIP: 212,410,397 bytes, SHA-256 `1a129f7a0dcb130221cfb16ce6eed19d1faf67e35ea22e7fafed015d452b13e9`. SQLite: 1,219,403,776 bytes, SHA-256 `9cb902b64b99642937a8a045ef7a4ede6ce36f427add8a036c69f1660fdf5954`. 683,644 nodes. Source commit `70e53b6748e7b206585fa25be6c5be265ff9cb5d`.

Build-only packages: `@sqlite.org/sqlite-wasm@3.54.1-build1` and `hash-wasm@4.12.0`. `npm pack` is version-pinned, with scripts disabled; archive integrity, individual hashes and license origins are recorded in `build-info.json`. Browser assets are served same-origin, not dynamically imported from a CDN. Review the build artifact and original license/notice files before the first Pages deployment. The build uses the Ubuntu canonical Apache 2.0 text if the SQLite npm tarball omits it; this fallback is disclosed, not proof of complete legal compliance.

## Installation and first test

In PowerShell 7:

```powershell
Set-Location C:\temp\rac-research-toolkit
git pull --ff-only
Expand-Archive -Path "$HOME\Downloads\rac-research-toolkit-v0.3.0b-browser-lab-preview.zip" -DestinationPath . -Force
git add browser-lab tools/browser-lab tests/browser-lab docs/browser-technology-lab.md .github/workflows/browser-technology-lab.yml ROADMAP.md
git commit -m "Add SQLite WASM OPFS browser technology lab"
git push
git rev-parse HEAD
```

Workflow:
https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml

First run: `publish=false`, `full_catalogue=true` (one 212 MB full public Release download on Chromium runner); or `full_catalogue=false` for only small synthetic fixtures. Chromium, Firefox and WebKit run real WASM/OPFS checks against a temporary one-row test catalogue; it is never deployed. Tests include rejection of a mutated ZIP, exact import, read-only verification, signature query, another-tab protection and restart in the same profile. Chromium is the deployment gate; Firefox/WebKit failures are intentionally diagnostic, not hidden. Full catalogue test downloads through Python on the runner then selects the local file; **not** evidence of successful cross-origin browser download. Python/Node only required for build/tests, not browser use. Upload all evidence ZIPs and, initially, the site artifact for review. No changes needed in the data repository.

## Deployment and live test (after build evidence reviewed)

Before enabling Pages confirm there is no existing project site that must be preserved. The workflow would replace the root of the toolkit project Pages site, not merge existing pages. Select GitHub Actions as the Pages source:
https://github.com/newyear2006/rac-research-toolkit/settings/pages

Run workflow with `publish=true` and `full_catalogue=false` (avoids another full CI download; repeat small fixtures). Deployment only on main after the Chromium gate. It uses standard Pages actions with least-privilege permissions. A separate Chromium job probes the actual deployed origin and records success or failure; no large download. Expected URL (not yet verified as published):
https://newyear2006.github.io/rac-research-toolkit/

Open in normal Edge or Chrome (not private mode), one tab only. Run CORS probes first, request persistence if desired, then select the existing local database or the exact ZIP. Direct and REST download are explicit alternative actions; do not retry failed downloads repeatedly. After a successful import, run the reference signature, then close browser and reopen the same URL/profile. Export one JSON report after initial installation and another after restart. A downloaded DB is reused only after matching verified local marker and quick_check/identity checks; no full byte rehash on reopen. Report contains public reference result but not user search queries. The app does not have a service worker yet, so the HTML and WASM shell still needs network on page load; SQL queries run locally after startup.

Existing local native database (if default cache):
```powershell
Join-Path $HOME '.rac-research-toolkit\catalogues\catalogue-2026-12-18-v1\catalogue.sqlite'
```

## Design and limitations

- Dedicated module worker; official SAH-pool VFS with `preserveOnInitFailure: true`; no COOP/COEP needed according to SQLite docs. Web Locks protect the entire lab session; simultaneous tabs are rejected, not transparently coordinated. Storage estimate and persistence are advisory; OPFS is origin/profile-specific and can be evicted/deleted. It is not a backup or encrypted storage.
- Direct release URL, REST metadata, and API asset route with octet-stream are probed separately. HEAD does not establish GET success. Single range request requests 64 bytes, aborts after first returned stream chunk, and reports status/redirect, accessible headers and bytes consumed. Server/browser may transmit more; `fetch` failure does not prove CORS. No signed redirect query strings retained. No bypass or proxy. Same-origin ZIP hosting is deliberately not included in this preview; no 212 MB mirror on Pages. Manual file import is the stable fallback.
- Remote ZIP is streamed into temporary OPFS, then SHA-256 checked, then decompressed with browser `DecompressionStream('deflate-raw')`. Strict one-entry ZIP32 parser (only `catalogue.sqlite`, stored/deflate, exact sizes, no ZIP64 central directory); verified raw SQLite input also accepted. This is intentionally not a general ZIP extractor. Current exact release is below ZIP32 limits; full-release test will verify the actual structure. For larger future databases we will extend ZIP support or use a vetted ZIP64 library.
- SAH `importDb` pulls successive chunks; hash calculated on exact incoming SQLite bytes, size capped; no whole-file `arrayBuffer` for ZIP or SQLite. Raw file and decompressed ZIP checked against fixed SHA. SQL opens read-only, enables query_only, checks identity, node count, SQLite integrity, foreign keys and FTS5 read probe before writing verified marker. SQL result queries use bound parameters; FTS5 tokenization/weights align with current Python CLI for implemented filters. Full cross-language comparison of result objects is not implemented. Full FTS5 external-content write-form integrity check not performed in browser; it was done in original release verification.
- Successful incoming hash is not an independent hash of SAH on-disk bytes. On reopen quick_check plus identity and reference tests are used; full stream rehash of the SAH stored bytes is not yet implemented. Some SQLite import paths may normalize header bytes. A crashed import may leave an unverified file; it is not overwritten or silently accepted, and this preview has no cleanup manager. Normal errors clean up the new candidate only. Existing verified versions are not deleted. The name includes tag and full digest, but this lab only exposes the pinned first release; version list/switching come in v0.3.0c.
- Automatic download needs at least 1,431,814,173 bytes (ZIP + DB) available plus headroom; local file import needs at least the DB size plus headroom. Estimates do not guarantee sufficient physical space. No full-browser peak-RAM instrumentation yet. Timing is reported for download, ZIP verification, SQLite import (including hashing), integrity and reopen.
- No authentication, CDN runtime, telemetry, service worker, private materials, public queries or mirror. Pages bandwidth is used only for the small application. Direct browser CORS is unproven until Pages-origin probe. Local test on localhost does not establish CORS on Pages.

Documentation:
https://www.sqlite.org/wasm/doc/trunk/persistence.md
https://www.sqlite.org/wasm/doc/trunk/api-oo1.md
https://github.com/sqlite/sqlite-wasm/releases
https://github.com/Daninet/hash-wasm
https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

## Runner compatibility correction (v0.3.0b, 2026-12-18)

Initial run https://github.com/newyear2006/rac-research-toolkit/actions/runs/50344306691 built the site successfully, but all three browser jobs failed in `Install pinned browser test runner`, before browser tests. Detailed logs require sign-in. A likely explanation is GitHub's migration of `ubuntu-latest` to Ubuntu 26.04 (October 19–November 19, 2026), which predates support in our pinned Playwright 1.56.0. See https://github.com/actions/runner-images/issues/14748 and https://github.com/microsoft/playwright/issues/40117. Exact error text is not independently confirmed.

The browser test and live-CORS jobs now use `ubuntu-24.04`; Playwright and WASM versions are unchanged. Environment, pip installation, OS dependency installation and browser binary download are separate steps, with logs under `evidence/` and an unconditional upload. Explicit bash preserves nonzero pipeline exit codes. Build and deployment jobs remain unchanged.

Start a **new** manual run on main (not Re-run jobs on the old commit). First use `publish=false`, `full_catalogue=false` to isolate the small fixture tests. Once the Chromium fixture works, use `publish=false`, `full_catalogue=true` for the full data test. Upload browser evidence even if it contains only setup logs. No new RAC requests or release changes.

## Browser-stage diagnostics correction (v0.3.0b, run 50345249152)

All three Playwright browser installations on Ubuntu 24.04.5 completed. All three fixture checks reported `Page.wait_for_function: Timeout 60000ms exceeded.` The old reports did not record which wait failed or the page/worker state. This is not yet a diagnosis of the underlying failure. No full catalogue or Pages/CORS test was performed in this run.

This patch adds explicit worker initialization/import stages, startup/worker error events, and makes a rejected persistence-status query nonfatal. The fixture test now stops on explicit unexpected app errors; records the exact failed stage, traceback, page state, console errors, worker starts and failed HTTP requests; and attempts a screenshot while the browser is still open. Full and fixture evidence are separate. No user data is used. It also checks the reference ArchivesSpace URI from the structured result, not the visible table (which never displayed that URI), and waits for a new reference-query event after reopening, rather than accepting stale table rows.

Re-run with `publish=false`, `full_catalogue=false`. Inspect `fixture/browser-diagnostics.json`, `fixture/failure.png` (if capture was possible), and the top-level browser JSON for each engine. This is a targeted diagnostic correction, not proof of a fixed browser runtime. Node-based SQLite WASM 3.54.1 FTS5 smoke and the nine existing core tests passed locally using the uploaded build; actual Chromium navigation in the local container is blocked by administrator policy. Keep the pinned Ubuntu/Playwright and library versions unchanged while isolating the next error.

## SQL binding correction and WebKit capability diagnostics (run 50346949435)

The uploaded diagnostics for https://github.com/newyear2006/rac-research-toolkit/actions/runs/50346949435 establish that Chromium and Firefox completed `initialize-sah-pool` and failed at `fts5-smoke` with `This statement has no bindable parameters.` WebKit failed earlier, at `opfs-directory`: `undefined is not an object (evaluating 'navigator.storage.getDirectory')`. All four uploaded ZIPs passed ZIP CRC checks. Site build commit `ae81f9077a03e0211af9c55f775114a366221ffe`; 9 SQLite and 71 hash-wasm manifest-listed file digests matched.

The common SQL helpers now omit binding for parameterless statements and preserve nonempty parameter arrays. The real WASM regression test (`test-wasm-sql.mjs`) runs after the exact vendor build, before browser jobs; it uses the same helpers as the worker and tests the old failing call, scalar and object queries, PRAGMAs, FTS5, and bound values. Local tests using the uploaded vendor binaries: 4/4 new tests and 9/9 existing core tests passed. No actual browser import was performed locally in this correction.

The WebKit result is a separate capability failure, not proof that Safari lacks OPFS. The harness already uses `launch_persistent_context` with a real profile, so the documented ephemeral-context restriction is not a sufficient explanation. The worker now reports secure-context and storage API capability fields and fails explicitly if OPFS is absent; the harness also records the page-side capabilities. No unsupported storage fallback, WebKit flags, or browser security changes are made. WebKit remains diagnostic/non-gating as before, pending a supported engine/OS combination or real Safari validation. See https://playwright.dev/python/docs/api/class-browsercontext and https://www.sqlite.org/wasm/doc/trunk/persistence.md. Chromium remains the gate; Firefox remains diagnostic in the workflow, but inspect its actual result before declaring cross-browser compatibility.

Re-run on main with `publish=false`, `full_catalogue=false`. Inspect the fixture evidence for each engine. Only after successful small-fixture import/restart in Chromium proceed to a full-catalogue run. Full-sized OPFS import, Pages-origin CORS and Safari compatibility remain unverified. No package versions, published releases or native clients changed.


## macOS 26 ARM64 diagnostic (2026-12-18)

Run the same fixture test on `macos-26` (Apple Silicon M1); no Intel or full catalogue download is needed for this diagnostic. The existing Linux test jobs and publication gate are unchanged. Playwright remains pinned to 1.56.0 for comparability; its host-platform implementation maps newer macOS versions to its macOS 15 ARM64 build. Installation and execution on Tahoe therefore remain experimental, not proven. If this fails, evaluate a newer pinned Playwright release on both Linux and macOS before drawing an OS-specific conclusion. Playwright WebKit is not stock Safari. See https://github.com/microsoft/playwright/blob/v1.56.0/packages/playwright-core/src/server/utils/hostPlatform.ts and https://docs.github.com/en/actions/reference/runners/github-hosted-runners . The independent macOS evidence artifact is uploaded even if the test fails.

Run 50349457584 (toolkit c56cae07285d7f0455c2be83c2c75a7332294f0d) passed the full Chromium local ZIP import: 1,219,403,776 bytes, 683,644 nodes, total 18,273 ms, ZIP phase 813 ms, import 10,300 ms, validation 7,148 ms, reopen 4,713 ms, reference lookup 2 ms. Browser received a local file; internet download is excluded. On restart no database transfer was reported, but the application was served from localhost and the full SHA-256 was not recomputed. Persistence permission was false. This is not a PWA/offline test, a peak RAM measurement, or a Pages CORS result.

## macOS 26 persistent-profile launch correction (run 50351160597)

The uploaded macOS evidence ZIP (SHA-256 d576804d094ad10cae4b731c1c703dd440e41c7d05f9bb369638f49d75eed249) passed CRC checks. Runner: macOS 26.7.3 (25G342), arm64, image macos26 20261215.0569.1, Python 3.12.10. Playwright 1.56.0 installed and downloaded WebKit 26.0 build 2215 (`webkit-mac-15-arm64.zip`), but `launch-first-profile` failed with `Playwright.setDownloadBehavior: Browser started with no default context`. No page navigation, SQLite or OPFS check was reached. This matches the upstream report https://github.com/microsoft/playwright/issues/37909 (maintainer confirms a macOS 26-specific fix in playwright-browsers PR 1910). 

Pin only the diagnostic macOS job to Playwright 1.66.0 (published 2026-12-10, ARM64 wheel: https://pypi.org/project/playwright/1.66.0/). The newer version is a test candidate, not an already validated fix for this runner. Linux jobs, Pages gate, site and database remain unchanged. The version difference means this is no longer a controlled comparison of the same WebKit build on two operating systems. If needed, qualify the same newer version on Linux separately in a later run. A successful Playwright WebKit test is not a stock Safari test. Run on main with publish=false and full_catalogue=false; no new deployment or full database download is necessary. YAML parsed and non-macOS jobs compared against the preceding patch locally; actual macOS execution remains pending.

## v0.3.0c – Browser Catalogue Manager preview

The existing origin, Web Lock, SAH-pool directory/name and verification marker format are retained. The successful WebKit on macOS 26 ARM64 fixture run 50354359895 used Playwright 1.66.0 / WebKit 27.2 and SQLite 3.54.1. Linux WebKit lacks the Storage API in our earlier test; native Safari and full macOS/Firefox catalogue imports are still untested.

### Version policy

`browser-lab/catalogue-manifest.json` is the current pinned release, and `catalogue-history.json` is an additive array of reviewed older release manifests. Do not remove historical manifests or reuse tags with other content. To introduce a new release, move the previous manifest to the history array and replace the current one only after verifying the immutable new release and asset hashes. No automatically trusted remote manifest or arbitrary file import. Only the first real catalogue exists now; CI generates two distinct small synthetic fixtures to test switching. Those fixtures are never deployed. The selected version and the active search version are distinct; only a verified open/install activates it. Source links always use the active version's commit. `active-catalogue.json` records the successful active version, with migration from old markers when absent. On restart, the active version is reopened without a ZIP download. No automatic deletion or overwrite; corrupt/unverified files are preserved for investigation. The list shows expected database bytes per locally verified version, not exact per-file physical OPFS usage; aggregate quota/usage is the browser estimate.

The explicit stored SHA-256 check reads `sqlite_dbpage` in page order with an incremental hash in the worker, using the existing read-only connection or a temporary read-only connection. Reference: https://www.sqlite.org/dbpage.html . A mismatch invalidates the marker and closes the affected active DB; the file itself remains. A normal reopen uses quick_check, foreign keys, schema/identity, FTS5, not a full SHA-256 scan. The Node/WASM test hashes a synthetic SQLite database byte for byte; the OPFS-specific hash and actual full catalogue must be tested in CI. SAH import can rewrite SQLite header WAL flags; a mismatch is never silently accepted. No full-size `exportFile()` buffer.

### Download options

Automatic installation is an explicit user action; reuse is checked before any probes. When absent, the application probes release/API transport and tries release, API (when asset ID known), then the matching same-origin mirror; manual file import remains available. The separate Pages button directly uses the verified mirror without CORS attempts. All ZIP downloads are bounded by pinned size and hash, then the SQLite import is validated. Temporary ZIP files are deleted on normal completion or caught failure. If a browser is killed during download, a leftover temporary file is possible; crash-recovery cleanup is a future task. The OPFS installation stays local. No full download occurs on page open. The progress bar shows current transfer phase; during validation an indeterminate bar and elapsed time are shown. Search is enabled only after validation.

`mirror_catalogue: true` together with `publish: true` downloads only the current immutable ZIP into the temporary Pages artifact, checks its pinned SHA-256 and size, and rejects a site of 1 GB or larger. The ordinary `rac-browser-lab-site` artifact is uploaded before the ZIP is added; no binary enters Git. A versioned URL is used (`catalogues/<tag>/catalogue.sqlite.zip`), but Pages itself is mutable, so permanent citations must use the immutable release. Old mirror URLs are not guaranteed to remain deployed. Bandwidth soft limit 100 GB/month, roughly 470 first installs of the current ZIP excluding other traffic. Reference: https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits . The actual 212 MB Pages transfer must still be validated. Set `mirror_catalogue: false` to publish without a mirror. Small same-origin ZIP probe is checked after deployment when a mirror was requested. CORS probes log browser diagnostics and omit query strings. The separate monthly compatibility monitor (15th, 07:23 UTC, best-effort GitHub scheduling) and manual dispatch use only bounded probes; evidence is Actions artifacts retained 90 days, not yet permanent versioned reports. No direct RAC calls.

### Test and deployment sequence

1. On main, dispatch the technology lab with `publish=false`, `full_catalogue=false`, `mirror_catalogue=false`. Verify two-fixture switch, rejected import, exact stored hashes, same-origin import, cache reuse, old-marker migration and two browser restarts. macOS remains diagnostic, Chromium publication gate unchanged.
2. Repeat with `publish=false`, `full_catalogue=true` for a full stored hash on Chromium (one large release download).
3. Deploy with `publish=true`, `full_catalogue=false`, `mirror_catalogue=true`. The mirror is built and its bounded probe executed from Pages. The already installed local database should be reused; for a genuine clean download use a separate browser profile (do not delete research data).

URLs:
https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-technology-lab.yml
https://github.com/newyear2006/rac-research-toolkit/actions/workflows/browser-compatibility-monitor.yml
https://newyear2006.github.io/rac-research-toolkit/

Offline app-shell service worker, automatic discovery of newly published manifests, verified recovery/removal of damaged local versions, permanent compatibility reports and full browser/Python/PowerShell result parity remain future steps. Do not treat OPFS as a backup.


### v0.3.0c: operation-scoped browser waits

Run 50357003987 showed that the expected `import-error` from the corrupted fixture
was being reused as a failure condition during later version selection/activation.
Chromium and Firefox diagnostics subsequently recorded the successful cached switch
with `downloadedBytes: 0`; macOS WebKit stopped before activation. Linux WebKit
still lacks the storage API in this environment.

Every browser wait now requires an explicit event baseline captured before the
operation (zero only for a new page). The predicate returns the outcome of that
operation in one evaluation; expected rejection checks require a fresh error
and completed UI operation. Six Node-backed regression tests run before the
WASM build. No application, OPFS layout, data release or dependency changes.
Repeat the synthetic fixture workflow (`publish=false`, `full_catalogue=false`,
`mirror_catalogue=false`) before running the full catalogue or publishing.
