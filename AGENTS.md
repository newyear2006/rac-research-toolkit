# Development handoff

Read `README.md`, `ROADMAP.md`, `docs/README.md`, the latest dated validation record and `WORKFLOWS.md` before implementing. The repository is the durable project context; historical notes are not current instructions. Use the actual source tree and tests as well as documentation. Current status: v4 monitor reporting accepted on 2026-12-19; v0.3.1a is next. Update the roadmap and evidence when this changes.

## Repository boundaries and principles

- Toolkit: `C:\temp\rac-research-toolkit` — code, documentation, tests, workflows, monitor reports. Data: `C:\temp\rac-research-data` — immutable catalogue releases, manifests and independent release tests. Do not mix the roles.
- PowerShell 7.4+ native objects and pipelines; local-first, research-first interface; read-only SQLite access; shared record identities and selection format across clients. Preserve OPFS names and app scope.
- Keep historical raw observations, SVGs, manifests and catalogue releases byte-exact. Never weaken hashes or infer online status from missing METS. Keep live monitor counts separate from fixed EAD/METS catalogue metrics. Observe documented RAC request limits and access restrictions.
- Do not silently deploy or publish. Keep CI/CD separation and stable workflow filenames. Keep private research and credentials out of exports and repositories.

## Maintainer collaboration

The maintainer develops on a separate Windows machine and applies changes manually. For each change, provide a downloadable unified patch or ZIP containing only changed/new files; state the expected base commit and target repository. Use complete copyable PowerShell commands with explicit `Set-Location`, `git pull --ff-only`, patch checking or ZIP extraction, relevant tests, explicit `git add` paths, commit message and `git push`. Stop on failed checks; never overwrite unrelated local changes. No commit/push is claimed until confirmed by the maintainer.

Provide full, visible, copyable workflow/run URLs (in chat, a small copy icon directly after the URL where supported, not a large button). Specify dispatch inputs and exact artifact(s) to return. The maintainer uploads workflow artifacts for analysis. Distinguish locally run tests, artifact evidence, maintainer browser acceptance and untested behavior. Record results with dates and commit/run identifiers, and update roadmap and documentation. Do not mark planned features complete without evidence.

For chat handoff, the maintainer uses `Export-RacProjectContext.ps1` to export both local repositories into one ZIP with Git status, HEAD, recent history and an inclusion/exclusion inventory. The export is a snapshot, not a full clone; inspect its metadata before assuming it matches remote main. Use the latest export as the patch basis, and request a new export when the local state diverges or cannot be verified. No full SQLite release is needed for routine source review.
