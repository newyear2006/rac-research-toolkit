# v0.3.0e – Progressive Web App preview

## Workflow quick start

No additional workflow or dispatch parameters. Push changes and automatic **CI – Browser Integration Tests** runs. Once required Chromium and Firefox jobs pass, run **CD – Deploy Production** (main only), then optionally **CI – Public Installation Test**. The production pipeline includes a full catalogue offline check and only publishes after the required tests pass. See [WORKFLOWS.md](../WORKFLOWS.md).

## Offline shell and independent catalogue storage

The build seals an explicit list of application, runtime, icon and manifest files with SHA-256. A classic service worker prefetches and checks every listed response before activation; it never caches the catalogue ZIP, SQLite file, external links, range responses or personal research. The production deployment reseals the shell after writing mirror metadata; fixture tests reseal after replacing the synthetic manifests. Cache names are content-addressed and scoped to the application URL. Old caches for the same scope are removed only during activation; no forced skipWaiting, no OPFS deletion or migration. A missing cached shell response fails closed rather than mixing releases. Browser eviction/clearing of storage may require reinstallation. The current build is not a permanent archive; data releases remain immutable.

Open the existing URL online and wait for `Offline-Anwendung bereit.`; the catalogue must already be installed to research offline. Use the browser's install menu where supported (installation UI is browser-dependent). Software updates are checked by the browser or via `Softwareupdate prüfen`; if a new worker is waiting, close all application tabs/windows and reopen. No forced reload. A failed shell integrity check leaves the previous active worker in place. If browser storage is damaged or cleared, reconnect and reinstall as necessary; do not casually clear site data. Source links require a network connection. CORS diagnostic probes and catalogue downloads are not offline features.

## Local research lists

Explicitly save one verified selection per catalogue tag and app path in localStorage. The existing PowerShell-compatible format carries the database SHA-256 and exact archive identities. Save and load both invoke the existing worker verification; loading a mismatched selection fails. Replacing or deleting a saved selection requires confirmation. Maximum 2 MiB per local list; the browser's own quota may be lower. JSON file export remains available (10 MiB limit). No automatic search history, no sync, no encryption. Export JSON for backup; clearing browser data or origin eviction may delete OPFS and lists. Do not commit private selections to Git. Browser profiles and devices do not share these lists.

## Verification

CI checks shell generation, integrity failures, deterministic versions, cache scope cleanup, and the URL allowlist. Chromium and Firefox synthetic integration runs install the worker, save a verified selection, fully close the browser, restart with the same profile and offline emulation enabled before navigation, require the navigation response from the service worker, reopen OPFS, execute the reference query and restore the selection. They assert no ZIP or SQLite in the shell cache and no new catalogue download. Full Chromium catalogue tests perform the same check. The public installation test repeats it for a deployed PWA without a second full download. WebKit remains diagnostic; the offline emulation step is not required there. Native installation UI and controlled live update from a previously deployed version still require browser verification; local unit tests do not prove these work.

## Status on 2026-12-19

Full Chromium offline restart and selection restoration passed in run [50459818596](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50459818596); synthetic Chromium and Firefox offline tests passed too. The maintainer reported desktop PWA installation and offline use and mobile usability. Mobile offline storage, native Safari and controlled two-version PWA updates still need separate tests. The production deployment reached Pages, but its final CORS UI test failed; see [validation record](validation-2026-12-19.md).
