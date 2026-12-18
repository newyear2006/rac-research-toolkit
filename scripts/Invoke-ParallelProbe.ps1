# Fixed, small probe. No retries, no alternate identities, no asset requests.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$shard = [int]$env:RAC_PROBE_SHARD
if ($shard -notin @(0,1)) { throw 'Invalid shard' }
if ($env:RAC_PROBE_LIVE -notin @('true','false')) { throw 'Invalid live setting' }
$live = $env:RAC_PROBE_LIVE -eq 'true'
$root = Join-Path $PSScriptRoot '..'
$config = Get-Content -Raw (Join-Path $root 'config/parallel-probe.json') | ConvertFrom-Json
$samples = @($config.samples)
if ($samples.Count -ne 8) { throw 'Fixed eight-record budget exceeded or incomplete' }
$seen = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
foreach ($sample in $samples) {
    if ($sample.uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]{22}$' -or -not $seen.Add([string]$sample.uri)) { throw 'Invalid or duplicate URI' }
}
$out = Join-Path (Get-Location) 'probe-output'
New-Item -ItemType Directory -Force $out | Out-Null
$log = Join-Path $out 'requests.jsonl'
function Add-Event($event) {
    Add-Content -LiteralPath $log -Value ($event | ConvertTo-Json -Compress -Depth 8) -Encoding utf8
}
for ($i = $shard; $i -lt 8; $i += 2) {
    $uri = [string]$samples[$i].uri
    $isObject = $uri.StartsWith('/objects/', [StringComparison]::Ordinal)
    $url = 'https://api.rockarch.org' + $uri
    if (-not $isObject) { $url += '/children?limit=1' }
    # Ten seconds per worker; with two workers the nominal aggregate pace is no
    # greater than one start per five seconds on average, not a strict global limiter.
    if ($live) { Start-Sleep -Seconds 10 }
    $file = "response-$i.json"
    $path = Join-Path $out $file
    $event = [ordered]@{index=$i; shard=$shard; live=$live; uri=$uri; url=$url; started_utc=[DateTimeOffset]::UtcNow.ToString('o'); finished_utc=$null; status=$null; retry_after=$null; sha256=$null; file=$null; error=$null}
    try {
        if ($live) {
            # Standard PowerShell headers; never follow redirects or retry a refusal.
            $response = Invoke-WebRequest -Uri $url -Method Get -SkipHttpErrorCheck -MaximumRedirection 0 -TimeoutSec 30 -OutFile $path -PassThru
            $event.status = [int]$response.StatusCode
            if ($response.Headers.ContainsKey('Retry-After')) { $event.retry_after = (@($response.Headers['Retry-After']) -join ', ') }
        } else {
            if ($isObject) {
                $fixture = @{uri=$uri; title=$samples[$i].title; online=$true; files=@(@{title='Synthetic file'; download=$null; manifest=$null})}
            } else {
                $fixture = @{count=0; next=$null; previous=$null; results=@()}
            }
            $fixture | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $path -Encoding utf8
            $event.status = 200
        }
        if (Test-Path -LiteralPath $path) {
            $event.file = $file
            $event.sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        }
        if ($event.status -ne 200) { throw "HTTP $($event.status); stop without retry" }
        $body = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json -AsHashtable
        if ($body -isnot [System.Collections.IDictionary]) { throw 'Expected a JSON object' }
        if ($isObject) {
            if ([string]$body['uri'] -cne $uri -or $body['files'] -isnot [array] -or $body['online'] -isnot [bool]) { throw 'Unexpected object detail shape or URI mismatch' }
        } else {
            if ($body['results'] -isnot [array]) { throw 'Unexpected children response shape' }
        }
    } catch {
        $event.error = $_.Exception.Message
        $event.finished_utc = [DateTimeOffset]::UtcNow.ToString('o')
        Add-Event $event
        throw
    }
    $event.finished_utc = [DateTimeOffset]::UtcNow.ToString('o')
    Add-Event $event
}
