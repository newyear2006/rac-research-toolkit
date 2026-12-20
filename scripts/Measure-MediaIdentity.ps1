#Requires -Version 7.4
[CmdletBinding()]
param([string]$Output='media-identity-evidence')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Import-Module (Join-Path $PSScriptRoot 'RacApi.psm1') -Force
$root=Split-Path -Parent $PSScriptRoot
$config=Get-RacJson (Join-Path $root 'config/monitor.json')
$config.request_delay_seconds=[Math]::Max(10,$config.request_delay_seconds)
$config.max_attempts=1
$config.timeout_seconds=30
$plan=Get-RacJson (Join-Path $Output 'plan.json')
$requests=@($plan.requests)
if ($requests.Count -gt 8) { throw 'Detail request budget exceeded' }
$seen=[System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
if (Test-Path -LiteralPath (Join-Path $Output 'rac-requests.jsonl')) { throw 'Refusing to repeat an observation' }
for ($i=0; $i -lt $requests.Count; $i++) {
    $q=$requests[$i]
    if ($q.uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]+$' -or
        $q.file -cne ('detail-{0:00}.json' -f ($i+1)) -or -not $seen.Add($q.uri)) { throw 'Invalid plan' }
    if (Test-Path -LiteralPath (Join-Path $Output $q.file)) { throw 'Detail already exists' }
}
foreach ($q in $requests) {
    $path=Join-Path $Output $q.file
    $null=Invoke-RacJson -Url ('https://api.rockarch.org'+$q.uri) -Destination $path -Log (Join-Path $Output 'rac-requests.jsonl') -Config $config
    python (Join-Path $PSScriptRoot 'media_identity_preview.py') check-response --uri $q.uri --file $path
    if ($LASTEXITCODE -ne 0) { throw 'Invalid detail response; stopping without retry' }
}
