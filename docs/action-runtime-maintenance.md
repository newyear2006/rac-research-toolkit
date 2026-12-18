# GitHub Actions runtime baseline (2026-12-18)

Node.js 20 deprecation annotations must be fixed in the referenced Action,
not hidden via environment flags. The version of Node used by our build
(`node-version: '22'`) is independent of the runtime in an Action's metadata.

Reviewed upstream metadata (major tags, not immutable commit pins):

- https://github.com/actions/upload-artifact/blob/v6/action.yml (node24)
- https://github.com/actions/download-artifact/blob/v7/action.yml (node24)
- https://github.com/actions/upload-pages-artifact/blob/v5/action.yml (composite; nested upload-artifact v7.0.1)
- https://github.com/actions/deploy-pages/blob/v5/action.yml (node24)
- https://github.com/actions/checkout/blob/v5/action.yml (node24)
- https://github.com/actions/checkout/blob/v6/action.yml (node24)
- https://github.com/actions/setup-node/blob/v5/action.yml (node24)
- https://github.com/actions/setup-python/blob/v6/action.yml (node24)
- https://github.com/actions/setup-dotnet/blob/v5/action.yml (node24)
- https://github.com/actions/upload-artifact/blob/v7/action.yml (node24; also used by Pages)

Before adding or updating an Action, inspect its exact `runs.using` and,
for composite Actions, the nested Actions. Keep working tool and browser
versions unchanged unless a separate upgrade is needed. The CI check
reviews the known families and single-line uses declarations without
network access; new families, unusual YAML syntax and changes upstream
still require manual review. Check actual run annotations after upgrades.

Use the small browser fixture run first; exercise Pages deployment and
cross-job artifact transfers during normal integration tests. Existing
immutable releases and locally installed catalogues are unaffected.
