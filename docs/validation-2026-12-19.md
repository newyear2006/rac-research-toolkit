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
