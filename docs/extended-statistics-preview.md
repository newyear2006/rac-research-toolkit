# Extended statistics preview (toward v0.2.0)

Install these three files into the existing v0.1.1 repository, preserving their paths. No existing files are replaced. Run **Actions → RAC Extended Statistics (preview) → Run workflow** on main. Leave `include_dates` off for the first run. The workflow shares the production concurrency group, is manually triggered only, has read-only repository permissions, and uploads the report, JSON responses and request log as an artifact; it never commits or deploys anything. Download the artifact if you want to retain the experimental report beyond 30 days.

The default run makes 12 sequential public API GET requests, excluding bounded transient retries. Optional start-year ranges add 12. It reuses the v0.1.1 `Invoke-RacJson` transport, including the stop-on-403 rule and at least five seconds between requests. A failed control aborts before the large scopes. A failed run preserves partial results but must not be treated as a successful measurement.

- Global facets and object-list counts: no inferred unique catalogue size. Counts >= 10,000 are potentially capped. Online media counts are object-list counts and cannot be summed without deduplication.
- RG12 control: compare online URI sets between unfiltered and online-filtered minimaps in the same run. Counts and statuses must agree.
- Large scopes: validate filtered hits and record total descendants, online objects and online collections separately. The denominator includes both objects and collections; it is not the archival-object denominator. Root scope itself is excluded. No cross-scope sum.
- Optional dates: indexed start-year ranges, not historical creation dates or interval overlaps; no claim that bins are exhaustive or disjoint.

Full unique-object catalogue size, exact counts above the list threshold, global PDF and canvas totals remain open. No PDF, manifest or bulk metadata downloads are made by this preview. A later bounded sample should validate file/manifest enumeration and page-count semantics before wider collection.

Local run (PowerShell 7.4+, from repository root):

```powershell
pwsh -NoProfile -File ./scripts/Measure-ExtendedStatistics.ps1
# Optional date ranges:
pwsh -NoProfile -File ./scripts/Measure-ExtendedStatistics.ps1 -IncludeDates
```

Source: https://docs.rockarch.org/argo-docs/use-api/ and https://github.com/RockefellerArchiveCenter/argo/blob/base/api_formatter/views.py . Public source inspected during preparation; deployed API semantics require live validation. No changes to the monthly production monitor in this preview.
