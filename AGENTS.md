# Development handoff

Read `README.md`, `ROADMAP.md`, `docs/README.md`, the latest dated validation record and `WORKFLOWS.md` before implementing. The repository is the durable project context; historical notes are not current instructions. Use the actual source tree and tests as well as documentation. Use the current roadmap and dated evidence for release status; do not infer acceptance from implementation. Update both when this changes.

## Repository boundaries and principles

- Toolkit: `C:\temp\rac-research-toolkit` — code, documentation, tests, workflows, monitor reports. Data: `C:\temp\rac-research-data` — immutable catalogue releases, manifests and independent release tests. Do not mix the roles.
- PowerShell 7.4+ native objects and pipelines; local-first, research-first interface; read-only SQLite access; shared record identities and selection format across clients. Preserve OPFS names and app scope.
- Keep historical raw observations, SVGs, manifests and catalogue releases byte-exact. Never weaken hashes or infer online status from missing METS. Keep live monitor counts separate from fixed EAD/METS catalogue metrics. Observe documented RAC request limits and access restrictions.
- Do not silently deploy or publish. Keep CI/CD separation and stable workflow filenames. Keep private research and credentials out of exports and repositories.

## Maintainer collaboration

The maintainer develops on a separate Windows machine and applies changes manually. For each change, provide a downloadable unified patch or ZIP containing only changed/new files; state the expected base commit and target repository. Use complete copyable PowerShell commands with explicit `Set-Location`, `git pull --ff-only`, patch checking or ZIP extraction, relevant tests, explicit `git add` paths, commit message and `git push`. All local Git, patch/ZIP installation and update-related helper commands must run in Windows PowerShell 5.1 with Git; do not assume local Python, Node.js or PowerShell 7. Wrap a multi-step installation in a single invoked script block (`& { ... }`) with terminating PowerShell errors and explicit checks of native command exit codes. Stop on failed checks; never overwrite unrelated local changes. Run tests requiring other runtimes in the existing GitHub Actions workflows rather than as mandatory local installation steps. No commit/push is claimed until confirmed by the maintainer.

This restriction applies only to the maintainer's repository-update process. It does not change the product architecture, the PowerShell 7.4+ module requirement, existing Python components, browser technologies, or CI runner/runtime requirements. Do not port components or lower project runtime requirements on this account.

Provide full, visible, copyable workflow/run URLs (in chat, a small copy icon directly after the URL where supported, not a large button). Specify dispatch inputs and exact artifact(s) to return. The maintainer uploads workflow artifacts for analysis. Distinguish locally run tests, artifact evidence, maintainer browser acceptance and untested behavior. Record results with dates and commit/run identifiers, and update roadmap and documentation. Do not mark planned features complete without evidence.

For chat handoff, the maintainer uses `Export-RacProjectContext.ps1` to export both local repositories into one ZIP with Git status, HEAD, recent history and an inclusion/exclusion inventory. The export is a snapshot, not a full clone; inspect its metadata before assuming it matches remote main. Use the latest export as the patch basis, and request a new export when the local state diverges or cannot be verified. No full SQLite release is needed for routine source review.
