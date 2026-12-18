#Requires -Version 7.4
[CmdletBinding()]
param([string]$Root=(Split-Path -Parent $PSScriptRoot),[string]$Output='batch-metadata')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Import-Module (Join-Path $PSScriptRoot 'RacApi.psm1') -Force
$config=Get-RacJson (Join-Path $Root 'config/monitor.json')
$config.request_delay_seconds=[Math]::Max(10,$config.request_delay_seconds)
$config.max_attempts=1
if (Test-Path -LiteralPath $Output) {throw 'Output already exists'}
New-Item -ItemType Directory -Path $Output | Out-Null
$api='https://api.rockarch.org'
$c='/collections/WBgsAabwTayvkT9f8huTSL/children'
$m='/collections/iqYdKDR7vDiPyXDWrD9R9C/children'
$queries=[ordered]@{
    'colton-page1'="${c}?limit=4"
    'colton-page2'="${c}?limit=4&offset=4"
    'colton-all'="${c}?limit=10"
    'colton-online'="${c}?limit=10&online=true"
    'rg12-first'="${m}?limit=10"
    'rg12-online'="${m}?limit=10&online=true"
    'colton-control'='/objects/WXQSqEjuAcafiT7cmDXXhQ'
}
foreach ($q in $queries.GetEnumerator()) {
    $null=Invoke-RacJson -Url ($api+$q.Value) -Destination (Join-Path $Output ($q.Key+'.json')) -Log (Join-Path $Output 'requests.jsonl') -Config $config
}
