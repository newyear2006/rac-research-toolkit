# Third-party notices and data provenance

This inventory is a starting point for release review, not certification of a complete rights audit. Preserve all original notices, copyright statements and license terms. Do not apply the project AGPL grant to third-party code as if it were owned by the maintainer.

| Component | Observed license / evidence |
|---|---|
| `@sqlite.org/sqlite-wasm@3.54.1-build1` | Apache-2.0 npm metadata; SQLite core is public domain per upstream. See https://sqlite.org/copyright.html and https://github.com/sqlite/sqlite-wasm. Existing build copies package notices or the disclosed canonical Apache text fallback. |
| `hash-wasm@4.12.0` | MIT per npm metadata and original bundled LICENSE; https://github.com/Daninet/hash-wasm. |
| Microsoft.Data.Sqlite / SQLitePCLRaw native provider and transitive runtimes | See original NuGet metadata, MIT/Apache notices and exact package provenance in each provider release; https://github.com/dotnet/efcore and https://github.com/ericsink/SQLitePCL.raw. Do not infer the license of every binary from a package family name. |
| Python / PowerShell / Node.js / Git / browser / Playwright / Actions and OpenTimestamps client | External runtime/build tooling under their own respective licenses; review actual packaged dependencies, not all tools are distributed by this project. |
| RAC public collection description and API metadata | CC0 upstream: https://docs.rockarch.org/archival-description-license/ and https://github.com/RockefellerArchiveCenter/data. Original archival objects/media are outside this grant. |

PWA `build-info.json` records exact package versions, archive integrity and license file paths. Original package notices are included under `vendor/` in the built site. The native provider's notice collection is documented in [catalogue updates](docs/catalogue-updates-preview.md). Before a release, review the actual artifacts and any upstream source distribution requirements; keep independent upstream terms intact under either project licensing option.
